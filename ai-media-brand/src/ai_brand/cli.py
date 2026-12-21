"""Command-line interface for the autonomous AI media brand."""

from __future__ import annotations

import argparse
from rich.console import Console
from rich.table import Table

import uvicorn

from ai_brand.analytics.insights_client import collect_insights_for_published
from ai_brand.analytics.optimizer import compute_strategy_summary
from ai_brand.cloud.storage import CloudStorageClient
from ai_brand.config import get_settings
from ai_brand.dashboard.app import create_app
from ai_brand.db import Database
from ai_brand.models import TopicStatus
from ai_brand.orchestrator import get_launch_readiness, run_autonomous_cycle
from ai_brand.publishing.pipeline import (
    approve_video,
    publish_due_reels,
    publish_reel,
    reject_video,
    schedule_approved_videos,
)
from ai_brand.research.pipeline import run_discovery_pipeline
from ai_brand.scripts.pipeline import run_script_generation_batch
from ai_brand.video.pipeline import produce_video_for_topic
from ai_brand.video.qa_inspector import VideoQAReport

console = Console()


def cmd_discover(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    console.print("[bold cyan]Running Phase 2 topic discovery & verification...[/bold cyan]")
    summary, selected = run_discovery_pipeline(
        settings=settings,
        db=db,
        check_remote_urls=not args.skip_url_check,
        select_top=not args.no_select,
    )

    console.print(
        f"\n[green]Run {summary.run_id} complete[/green] | "
        f"Sources: {summary.sources_succeeded}/{summary.sources_queried} | "
        f"Raw: {summary.raw_fetched} | Duplicates: {summary.duplicates_skipped} | "
        f"Rejected: {summary.rejected_count} | Queued: {summary.queued_count} | "
        f"Selected: {summary.selected_count}"
    )
    if summary.errors:
        console.print("[yellow]Source warnings:[/yellow]")
        for err in summary.errors:
            console.print(f"  - {err}")

    if selected:
        _print_topics_table(selected, title="Top Selected Topics for Today")
    return 0


def cmd_queue(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    status = TopicStatus(args.status) if args.status else None
    topics = db.list_topics(status=status, limit=args.limit)
    _print_topics_table(topics, title=f"Topics ({args.status or 'all'})")
    return 0


def cmd_stats(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    counts = db.get_counts_by_status()
    scripts = db.list_scripts(limit=100)
    console.print("[bold]Topic Counts by Status:[/bold]", counts)
    console.print(f"[bold]Scripts Generated:[/bold] {len(scripts)}")
    console.print(f"Database path: {settings.sqlite_path}")
    return 0


def cmd_generate_scripts(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    console.print("[bold cyan]Running Phase 3 grounded script generation & claim check...[/bold cyan]")
    records = run_script_generation_batch(settings=settings, db=db, limit=args.limit)
    if not records:
        console.print("[yellow]No SELECTED topics pending script generation.[/yellow]")
        return 0

    table = Table(title="Generated Scripts", show_lines=True)
    table.add_column("Key", width=12)
    table.add_column("Title", width=36)
    table.add_column("Words / Sec", width=12)
    table.add_column("Voice / Style", width=32)
    table.add_column("Claim Check", width=16)

    for rec in records:
        status_str = (
            "[green]PASSED[/green]"
            if rec.validation.passed
            else f"[red]FAILED[/red] ({len(rec.validation.issues)})"
        )
        table.add_row(
            rec.topic_key[:10],
            rec.payload.video_title[:70],
            f"{rec.validation.word_count}w / {rec.payload.estimated_duration_sec:.0f}s",
            f"{rec.payload.voice_name}\n{rec.payload.visual_style_direction}",
            status_str,
        )
    console.print(table)
    return 0


def cmd_collect_insights(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    recs = collect_insights_for_published(settings, db)
    summary = compute_strategy_summary(db)
    console.print(f"[green]Collected {len(recs)} Insights snapshot(s).[/green]")
    console.print(summary["summary"])
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    settings = get_settings()
    app = create_app(settings)
    console.print(f"[bold cyan]Starting Dashboard at http://{args.host}:{args.port}[/bold cyan]")
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


def cmd_sync_styles(_args: argparse.Namespace) -> int:
    settings = get_settings()
    styles_dir = settings.project_root.parent / "Styles folder used in the video"
    client = CloudStorageClient(settings)
    count = client.sync_styles_to_cloud(styles_dir)
    console.print(f"[green]Uploaded {count} asset files to cloud bucket '{settings.s3_bucket}'.[/green]")
    return 0


def cmd_run_cycle(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    report = run_autonomous_cycle(
        settings=settings,
        db=db,
        live_publish=args.live,
        max_renders=args.max_renders,
        target_topic_key=args.topic_key or None,
    )
    console.print("[bold green]Cycle report:[/bold green]", report)
    return 0


def cmd_publish_due(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    res = publish_due_reels(settings, db)
    insights = collect_insights_for_published(settings, db)
    console.print(f"[bold green]Publish-due result:[/bold green] {res} | insights={len(insights)}")
    return 0


def cmd_launch_check(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    state = get_launch_readiness(settings, db)
    table = Table(title="Phase 10 Controlled Launch Readiness", show_lines=True)
    table.add_column("Requirement", width=34)
    table.add_column("Status", width=16)
    for k, ok in state["checks"].items():
        table.add_row(k, "[green]READY[/green]" if ok else "[yellow]MISSING[/yellow]")
    table.add_row(
        "safe_approval_mode",
        "[green]ON (Approval Required)[/green]" if state["safe_approval_mode"] else "[red]OFF (Auto-Publish)[/red]",
    )
    console.print(table)
    console.print(
        f"Approved Reels: {state['approved_count']} | Waiting Approval: {state['waiting_approval_count']} | "
        f"Cloud 24/7 Ready: {state['ready_for_24x7_cloud']} | Live IG Ready: {state['ready_for_controlled_live_publish']}"
    )
    return 0


def cmd_approve_video(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    rec = approve_video(db, args.topic_key)
    console.print(f"[green]Approved[/green] {rec.topic_key} for scheduling/publishing.")
    return 0


def cmd_reject_video(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    rec = reject_video(db, args.topic_key)
    console.print(f"[yellow]Rejected[/yellow] {rec.topic_key}.")
    return 0


def cmd_schedule_reels(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    scheduled = schedule_approved_videos(settings, db)
    if not scheduled:
        console.print("[yellow]No unscheduled APPROVED videos found.[/yellow]")
        return 0
    for pub in scheduled:
        console.print(
            f"[green]Scheduled[/green] {pub.topic_key} -> {pub.scheduled_for_ist.isoformat() if pub.scheduled_for_ist else 'unset'}"
        )
    return 0


def cmd_publish_reel(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    rec = publish_reel(
        settings=settings,
        db=db,
        topic_key_prefix=args.topic_key,
        public_video_url=args.video_url or "",
        live=args.live,
    )
    console.print(
        f"[bold green]Publication Status:[/bold green] {rec.status.value} | "
        f"Topic: {rec.topic_key}"
    )
    if rec.permalink:
        console.print(f"Permalink: {rec.permalink}")
    return 0


def cmd_list_publications(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    pubs = db.list_publications(limit=30)
    table = Table(title="Instagram Publications & Schedule", show_lines=True)
    table.add_column("Key", width=12)
    table.add_column("Status", width=16)
    table.add_column("IST Slot", width=26)
    table.add_column("IG Media ID / Permalink", width=40)
    for p in pubs:
        table.add_row(
            p.topic_key[:10],
            p.status.value,
            p.scheduled_for_ist.isoformat() if p.scheduled_for_ist else "-",
            p.permalink or p.ig_media_id or p.public_video_url,
        )
    console.print(table)
    return 0


def cmd_collect_insights(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    recs = collect_insights_for_published(settings, db)
    summary = compute_strategy_summary(db)
    console.print(f"[green]Collected {len(recs)} Insights snapshot(s).[/green]")
    console.print(summary["summary"])
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    settings = get_settings()
    app = create_app(settings)
    console.print(f"[bold cyan]Starting Dashboard at http://{args.host}:{args.port}[/bold cyan]")
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


def cmd_sync_styles(_args: argparse.Namespace) -> int:
    settings = get_settings()
    styles_dir = settings.project_root.parent / "Styles folder used in the video"
    client = CloudStorageClient(settings)
    count = client.sync_styles_to_cloud(styles_dir)
    console.print(f"[green]Uploaded {count} asset files to cloud bucket '{settings.s3_bucket}'.[/green]")
    return 0


def cmd_run_cycle(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    report = run_autonomous_cycle(
        settings=settings,
        db=db,
        live_publish=args.live,
        max_renders=args.max_renders,
        target_topic_key=args.topic_key or None,
    )
    console.print("[bold green]Cycle report:[/bold green]", report)
    return 0


def cmd_publish_due(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    res = publish_due_reels(settings, db)
    insights = collect_insights_for_published(settings, db)
    console.print(f"[bold green]Publish-due result:[/bold green] {res} | insights={len(insights)}")
    return 0


def cmd_launch_check(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    state = get_launch_readiness(settings, db)
    table = Table(title="Phase 10 Controlled Launch Readiness", show_lines=True)
    table.add_column("Requirement", width=34)
    table.add_column("Status", width=16)
    for k, ok in state["checks"].items():
        table.add_row(k, "[green]READY[/green]" if ok else "[yellow]MISSING[/yellow]")
    table.add_row(
        "safe_approval_mode",
        "[green]ON (Approval Required)[/green]" if state["safe_approval_mode"] else "[red]OFF (Auto-Publish)[/red]",
    )
    console.print(table)
    console.print(
        f"Approved Reels: {state['approved_count']} | Waiting Approval: {state['waiting_approval_count']} | "
        f"Cloud 24/7 Ready: {state['ready_for_24x7_cloud']} | Live IG Ready: {state['ready_for_controlled_live_publish']}"
    )
    return 0


def cmd_show_script(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    rec = db.get_script(args.topic_key)
    if rec is None:
        # allow prefix match
        for item in db.list_scripts(limit=50):
            if item.topic_key.startswith(args.topic_key):
                rec = item
                break
    if rec is None:
        console.print(f"[red]No script found matching '{args.topic_key}'.[/red]")
        return 1

    p = rec.payload
    console.print(f"\n[bold cyan]{p.video_title}[/bold cyan] ({rec.topic_key})")
    console.print(f"[bold]Hook:[/bold] {p.main_hook}")
    console.print(f"[bold]Voice:[/bold] {p.voice_name} | [bold]Style:[/bold] {p.visual_style_direction}")
    console.print(f"[bold]Duration:[/bold] ~{p.estimated_duration_sec:.0f}s ({rec.validation.word_count} words)")
    console.print(f"[bold]Validation:[/bold] passed={rec.validation.passed} issues={rec.validation.issues}")
    console.print(f"\n[bold]Narration:[/bold]\n{p.narration}\n")
    console.print("[bold]Storyboard:[/bold]")
    for sc in p.storyboard:
        console.print(
            f"  {sc.scene_number}. [{sc.duration_sec:.1f}s | {sc.visual_asset_type.value}] "
            f"Text: \"{sc.on_screen_text}\" | Visual: {sc.visual_instruction}"
        )
    console.print(f"\n[bold]Instagram Caption:[/bold]\n{p.instagram_caption}")
    console.print(f"[bold]Hashtags:[/bold] {' '.join(p.hashtags)}")
    console.print(f"[bold]Sources:[/bold] {', '.join(p.source_references)}")
    return 0


def cmd_produce_video(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    scripts = db.list_scripts(limit=50)
    target_script = None
    if args.topic_key:
        for s in scripts:
            if s.topic_key.startswith(args.topic_key):
                target_script = s
                break
    else:
        for s in scripts:
            if s.validation.passed and db.get_video(s.topic_key) is None:
                target_script = s
                break
        if target_script is None and scripts:
            target_script = next((s for s in scripts if s.validation.passed), scripts[0])

    if target_script is None:
        console.print("[red]No matching generated script found. Run generate-scripts first.[/red]")
        return 1

    topic = db.get_topic(target_script.topic_key)
    if topic is None:
        console.print(f"[red]Topic {target_script.topic_key} missing from DB.[/red]")
        return 1

    console.print(f"[bold cyan]Producing 9:16 Reel for:[/bold cyan] {target_script.payload.video_title} ({topic.topic_key})")
    rec = produce_video_for_topic(
        settings=settings,
        db=db,
        topic=topic,
        script=target_script,
        fps=args.fps,
        run_vision_qa=not args.skip_vision_qa,
    )
    qa = VideoQAReport.model_validate_json(rec.qa_json)
    console.print(f"[green]Status:[/green] {rec.status.value} | [bold]MP4:[/bold] {rec.mp4_path}")
    console.print(
        f"Specs: {qa.width}x{qa.height} @ {qa.fps}fps | {qa.duration_sec}s | {qa.file_size_mb} MB | "
        f"Audio: {qa.integrated_lufs} LUFS (peak {qa.true_peak_dbfs} dBFS)"
    )
    console.print(f"Vision QA: {qa.vision_notes}")
    if qa.issues:
        console.print("[red]QA Issues:[/red]", qa.issues)
    return 0


def cmd_list_videos(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    videos = db.list_videos(limit=20)
    table = Table(title="Rendered Videos", show_lines=True)
    table.add_column("Key", width=12)
    table.add_column("Status", width=18)
    table.add_column("Duration", width=10)
    table.add_column("Style / Voice", width=32)
    table.add_column("MP4 Path", width=44)
    for v in videos:
        table.add_row(
            v.topic_key[:10],
            v.status.value,
            f"{v.duration_sec:.1f}s",
            f"{v.style_direction}\n{v.voice_name}",
            v.mp4_path,
        )
    console.print(table)
    return 0


def cmd_collect_insights(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    recs = collect_insights_for_published(settings, db)
    summary = compute_strategy_summary(db)
    console.print(f"[green]Collected {len(recs)} Insights snapshot(s).[/green]")
    console.print(summary["summary"])
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    settings = get_settings()
    app = create_app(settings)
    console.print(f"[bold cyan]Starting Dashboard at http://{args.host}:{args.port}[/bold cyan]")
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


def cmd_sync_styles(_args: argparse.Namespace) -> int:
    settings = get_settings()
    styles_dir = settings.project_root.parent / "Styles folder used in the video"
    client = CloudStorageClient(settings)
    count = client.sync_styles_to_cloud(styles_dir)
    console.print(f"[green]Uploaded {count} asset files to cloud bucket '{settings.s3_bucket}'.[/green]")
    return 0


def cmd_run_cycle(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    report = run_autonomous_cycle(
        settings=settings,
        db=db,
        live_publish=args.live,
        max_renders=args.max_renders,
        target_topic_key=args.topic_key or None,
    )
    console.print("[bold green]Cycle report:[/bold green]", report)
    return 0


def cmd_publish_due(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    res = publish_due_reels(settings, db)
    insights = collect_insights_for_published(settings, db)
    console.print(f"[bold green]Publish-due result:[/bold green] {res} | insights={len(insights)}")
    return 0


def cmd_launch_check(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    state = get_launch_readiness(settings, db)
    table = Table(title="Phase 10 Controlled Launch Readiness", show_lines=True)
    table.add_column("Requirement", width=34)
    table.add_column("Status", width=16)
    for k, ok in state["checks"].items():
        table.add_row(k, "[green]READY[/green]" if ok else "[yellow]MISSING[/yellow]")
    table.add_row(
        "safe_approval_mode",
        "[green]ON (Approval Required)[/green]" if state["safe_approval_mode"] else "[red]OFF (Auto-Publish)[/red]",
    )
    console.print(table)
    console.print(
        f"Approved Reels: {state['approved_count']} | Waiting Approval: {state['waiting_approval_count']} | "
        f"Cloud 24/7 Ready: {state['ready_for_24x7_cloud']} | Live IG Ready: {state['ready_for_controlled_live_publish']}"
    )
    return 0


def cmd_approve_video(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    rec = approve_video(db, args.topic_key)
    console.print(f"[green]Approved[/green] {rec.topic_key} for scheduling/publishing.")
    return 0


def cmd_reject_video(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    rec = reject_video(db, args.topic_key)
    console.print(f"[yellow]Rejected[/yellow] {rec.topic_key}.")
    return 0


def cmd_schedule_reels(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    scheduled = schedule_approved_videos(settings, db)
    if not scheduled:
        console.print("[yellow]No unscheduled APPROVED videos found.[/yellow]")
        return 0
    for pub in scheduled:
        console.print(
            f"[green]Scheduled[/green] {pub.topic_key} -> {pub.scheduled_for_ist.isoformat() if pub.scheduled_for_ist else 'unset'}"
        )
    return 0


def cmd_publish_reel(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    rec = publish_reel(
        settings=settings,
        db=db,
        topic_key_prefix=args.topic_key,
        public_video_url=args.video_url or "",
        live=args.live,
    )
    console.print(
        f"[bold green]Publication Status:[/bold green] {rec.status.value} | "
        f"Topic: {rec.topic_key}"
    )
    if rec.permalink:
        console.print(f"Permalink: {rec.permalink}")
    return 0


def cmd_list_publications(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    pubs = db.list_publications(limit=30)
    table = Table(title="Instagram Publications & Schedule", show_lines=True)
    table.add_column("Key", width=12)
    table.add_column("Status", width=16)
    table.add_column("IST Slot", width=26)
    table.add_column("IG Media ID / Permalink", width=40)
    for p in pubs:
        table.add_row(
            p.topic_key[:10],
            p.status.value,
            p.scheduled_for_ist.isoformat() if p.scheduled_for_ist else "-",
            p.permalink or p.ig_media_id or p.public_video_url,
        )
    console.print(table)
    return 0


def cmd_collect_insights(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    recs = collect_insights_for_published(settings, db)
    summary = compute_strategy_summary(db)
    console.print(f"[green]Collected {len(recs)} Insights snapshot(s).[/green]")
    console.print(summary["summary"])
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    settings = get_settings()
    app = create_app(settings)
    console.print(f"[bold cyan]Starting Dashboard at http://{args.host}:{args.port}[/bold cyan]")
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


def cmd_sync_styles(_args: argparse.Namespace) -> int:
    settings = get_settings()
    styles_dir = settings.project_root.parent / "Styles folder used in the video"
    client = CloudStorageClient(settings)
    count = client.sync_styles_to_cloud(styles_dir)
    console.print(f"[green]Uploaded {count} asset files to cloud bucket '{settings.s3_bucket}'.[/green]")
    return 0


def cmd_run_cycle(args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    report = run_autonomous_cycle(
        settings=settings,
        db=db,
        live_publish=args.live,
        max_renders=args.max_renders,
        target_topic_key=args.topic_key or None,
    )
    console.print("[bold green]Cycle report:[/bold green]", report)
    return 0


def cmd_publish_due(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    res = publish_due_reels(settings, db)
    insights = collect_insights_for_published(settings, db)
    console.print(f"[bold green]Publish-due result:[/bold green] {res} | insights={len(insights)}")
    return 0


def cmd_launch_check(_args: argparse.Namespace) -> int:
    settings = get_settings()
    db = Database.from_settings(settings)
    state = get_launch_readiness(settings, db)
    table = Table(title="Phase 10 Controlled Launch Readiness", show_lines=True)
    table.add_column("Requirement", width=34)
    table.add_column("Status", width=16)
    for k, ok in state["checks"].items():
        table.add_row(k, "[green]READY[/green]" if ok else "[yellow]MISSING[/yellow]")
    table.add_row(
        "safe_approval_mode",
        "[green]ON (Approval Required)[/green]" if state["safe_approval_mode"] else "[red]OFF (Auto-Publish)[/red]",
    )
    console.print(table)
    console.print(
        f"Approved Reels: {state['approved_count']} | Waiting Approval: {state['waiting_approval_count']} | "
        f"Cloud 24/7 Ready: {state['ready_for_24x7_cloud']} | Live IG Ready: {state['ready_for_controlled_live_publish']}"
    )
    return 0


def _print_topics_table(topics: list, title: str) -> None:
    table = Table(title=title, show_lines=True)
    table.add_column("Score", justify="right", style="bold green", width=6)
    table.add_column("Status", width=9)
    table.add_column("Source", width=22)
    table.add_column("Title", width=42)
    table.add_column("Pricing / Format", width=24)
    table.add_column("URL", width=36)

    for t in topics:
        table.add_row(
            f"{t.total_score:.1f}",
            t.status.value,
            t.source_name,
            t.title[:80],
            f"{t.verification.pricing_tier}\n{t.suggested_format}",
            t.canonical_url[:70],
        )
    console.print(table)


def main() -> int:
    parser = argparse.ArgumentParser(prog="ai-brand", description="Autonomous AI Instagram Media Brand CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_disc = sub.add_parser("discover", help="Fetch, verify, score, and select today's AI topics")
    p_disc.add_argument("--skip-url-check", action="store_true", help="Skip live HTTP verification of article links")
    p_disc.add_argument("--no-select", action="store_true", help="Keep candidates in queued status without promoting top 5")
    p_disc.set_defaults(func=cmd_discover)

    p_queue = sub.add_parser("queue", help="List discovered topics in the database")
    p_queue.add_argument("--status", choices=[s.value for s in TopicStatus], default=None)
    p_queue.add_argument("--limit", type=int, default=15)
    p_queue.set_defaults(func=cmd_queue)

    p_stats = sub.add_parser("stats", help="Show queue counts by status")
    p_stats.set_defaults(func=cmd_stats)

    p_gen = sub.add_parser("generate-scripts", help="Generate scripts & storyboards for selected topics")
    p_gen.add_argument("--limit", type=int, default=None, help="Max number of scripts to generate")
    p_gen.set_defaults(func=cmd_generate_scripts)

    p_show = sub.add_parser("show-script", help="Inspect a generated script and storyboard")
    p_show.add_argument("topic_key", help="Full or prefix topic_key")
    p_show.set_defaults(func=cmd_show_script)

    p_prod = sub.add_parser("produce-video", help="Render 9:16 MP4 and run automated QA")
    p_prod.add_argument("topic_key", nargs="?", default=None, help="Optional topic_key prefix")
    p_prod.add_argument("--fps", type=int, default=60)
    p_prod.add_argument("--skip-vision-qa", action="store_true")
    p_prod.set_defaults(func=cmd_produce_video)

    p_vids = sub.add_parser("list-videos", help="List rendered videos and QA status")
    p_vids.set_defaults(func=cmd_list_videos)

    p_app = sub.add_parser("approve-video", help="Approve a QA-passed Reel for scheduling")
    p_app.add_argument("topic_key", help="Full or prefix topic_key")
    p_app.set_defaults(func=cmd_approve_video)

    p_rej = sub.add_parser("reject-video", help="Reject a Reel so it is never published")
    p_rej.add_argument("topic_key", help="Full or prefix topic_key")
    p_rej.set_defaults(func=cmd_reject_video)

    p_sch = sub.add_parser("schedule-reels", help="Assign IST publishing slots to approved Reels")
    p_sch.set_defaults(func=cmd_schedule_reels)

    p_pub = sub.add_parser("publish-reel", help="Dry-run or live publish a Reel via Meta Graph API")
    p_pub.add_argument("topic_key", help="Full or prefix topic_key")
    p_pub.add_argument("--video-url", default="", help="Public HTTPS URL to MP4 (required for --live)")
    p_pub.add_argument("--live", action="store_true", help="Send to live Meta API (requires AUTO_PUBLISH_ENABLED=true)")
    p_pub.set_defaults(func=cmd_publish_reel)

    p_pubs = sub.add_parser("list-publications", help="List scheduled, dry-run, and published Reels")
    p_pubs.set_defaults(func=cmd_list_publications)

    p_ins = sub.add_parser("collect-insights", help="Fetch Meta Graph API Insights for published Reels")
    p_ins.set_defaults(func=cmd_collect_insights)

    p_dash = sub.add_parser("dashboard", help="Launch the web Control Dashboard")
    p_dash.add_argument("--host", default="127.0.0.1")
    p_dash.add_argument("--port", type=int, default=8000)
    p_dash.set_defaults(func=cmd_dashboard)

    p_sync = sub.add_parser("sync-styles", help="Upload Styles folder assets to S3/R2 cloud storage")
    p_sync.set_defaults(func=cmd_sync_styles)

    p_cyc = sub.add_parser("run-cycle", help="Run one complete autonomous pipeline cycle")
    p_cyc.add_argument("--live", action="store_true", help="Publish scheduled Reels if auto_publish_enabled=true")
    p_cyc.add_argument("--max-renders", type=int, default=None, help="Limit MP4 renders in this cycle")
    p_cyc.add_argument("--topic-key", default="", help="Optional specific script topic_key to prioritize rendering")
    p_cyc.set_defaults(func=cmd_run_cycle)

    p_chk = sub.add_parser("launch-check", help="Inspect Phase 10 cloud and Meta live-launch readiness")
    p_chk.set_defaults(func=cmd_launch_check)

    p_due = sub.add_parser("publish-due", help="Publish any scheduled Reels whose IST slot is due")
    p_due.set_defaults(func=cmd_publish_due)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
