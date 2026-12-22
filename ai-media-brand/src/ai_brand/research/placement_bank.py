"""Verified, evergreen IT placement interview question bank across all 6 categories.

Every entry traces to an official documentation page, RFC, paper, or well-known open-source
reference. Entries are explicitly tagged `general_interview_prep` (never fabricated
company-specific interview experiences).
"""

from __future__ import annotations

from datetime import datetime, timezone

from ai_brand.models import SourceCategory, TopicCandidate

PLACEMENT_SEED_BANK: tuple[tuple[SourceCategory, str, str, str, str], ...] = (
    # 1. DSA & Coding
    (
        SourceCategory.DSA_CODING,
        "Sliding Window vs Two Pointers: When to Use Which in Coding Interviews",
        "https://cp-algorithms.com/",
        "Master the exact pattern difference between sliding window and two pointers for subarray, substring, and sorted-array interview problems.",
        "Coding / DSA",
    ),
    (
        SourceCategory.DSA_CODING,
        "Dynamic Programming Memoization vs Tabulation Explained Visually",
        "https://en.wikipedia.org/wiki/Dynamic_programming",
        "How to spot overlapping subproblems and optimal substructure, and convert recursive solutions into bottom-up DP tables cleanly.",
        "Coding / DSA",
    ),
    (
        SourceCategory.DSA_CODING,
        "BFS vs DFS: Choosing the Right Graph Traversal in Interviews",
        "https://cp-algorithms.com/graph/breadth-first-search.html",
        "Why BFS guarantees shortest path in unweighted graphs while DFS excels at cycle detection, topological sort, and backtracking.",
        "Coding / DSA",
    ),
    (
        SourceCategory.DSA_CODING,
        "Binary Search on Answer: The Hidden Pattern Behind Hard Placement Problems",
        "https://cp-algorithms.com/num_methods/binary_search.html",
        "How monotonic feasibility checks turn allocation, capacity, and speed optimization problems into O(n log M) binary search solutions.",
        "Coding / DSA",
    ),
    # 2. System Design
    (
        SourceCategory.SYSTEM_DESIGN,
        "Consistent Hashing: Why Adding 1 Server Crashes 80% of Your Cache",
        "https://github.com/donnemartin/system-design-primer#consistent-hashing",
        "Why modulo hashing remaps most keys on resize, and how a circular hash ring with virtual nodes moves only ~K/N keys.",
        "HLD / Distributed Systems",
    ),
    (
        SourceCategory.SYSTEM_DESIGN,
        "Idempotency Keys: Why Double-Clicking Pay Never Charges Twice",
        "https://stripe.com/docs/api/idempotent_requests",
        "How payment APIs use client-generated idempotency keys and atomic storage to safely retry requests over unreliable networks.",
        "HLD / Backend API",
    ),
    (
        SourceCategory.SYSTEM_DESIGN,
        "Rate Limiter Algorithms: Token Bucket vs Fixed Window Explained",
        "https://cloud.google.com/architecture/rate-limiting-strategies-techniques",
        "Why fixed windows allow boundary bursts and how token bucket or sliding window logs smooth traffic across distributed APIs.",
        "HLD / Scalability",
    ),
    (
        SourceCategory.SYSTEM_DESIGN,
        "Database Sharding vs Partitioning: Scaling Past One Machine",
        "https://www.postgresql.org/docs/current/ddl-partitioning.html",
        "Key differences between horizontal partitioning inside one DB and sharding across nodes, plus shard-key pitfalls like hotspots.",
        "HLD / Databases",
    ),
    # 3. AI & Machine Learning
    (
        SourceCategory.AI_ML,
        "RAG vs Fine-Tuning: Which One Should You Pick in AI Interviews?",
        "https://arxiv.org/abs/2005.11401",
        "Clear tradeoff framework comparing Retrieval-Augmented Generation for fresh private knowledge vs fine-tuning for style, format, and domain behavior.",
        "AI / LLM Design",
    ),
    (
        SourceCategory.AI_ML,
        "KV Cache in LLM Serving: Why First Token Is Slow but Next Tokens Are Fast",
        "https://huggingface.co/docs/transformers/kv_cache",
        "How caching past attention key/value tensors eliminates redundant quadratic recomputation during autoregressive token generation.",
        "AI / LLM Systems",
    ),
    (
        SourceCategory.AI_ML,
        "Overfitting vs Underfitting: Bias-Variance Tradeoff in 60 Seconds",
        "https://scikit-learn.org/stable/auto_examples/model_selection/plot_underfitting_overfitting.html",
        "How to diagnose high bias vs high variance using learning curves and fix each with regularization, data, or model capacity.",
        "ML Fundamentals",
    ),
    # 4. Software Development
    (
        SourceCategory.SOFTWARE_DEV,
        "REST vs GraphQL vs gRPC: How Backend Teams Choose APIs",
        "https://grpc.io/docs/what-is-grpc/introduction/",
        "Concrete tradeoffs across payload size, over-fetching, streaming, browser support, and microservices latency.",
        "Backend / API Design",
    ),
    (
        SourceCategory.SOFTWARE_DEV,
        "Git Rebase vs Merge: What Actually Happens to Commit History",
        "https://git-scm.com/docs/git-rebase",
        "How merge preserves branch topology while rebase replays commits cleanly—and the golden rule of never rebasing shared branches.",
        "Developer Tooling",
    ),
    (
        SourceCategory.SOFTWARE_DEV,
        "JWT vs Session Cookies: Authentication Tradeoffs Every Fresher Must Know",
        "https://datatracker.ietf.org/doc/html/rfc7519",
        "Stateless token scaling vs instant server-side revocation, plus XSS and CSRF security hygiene.",
        "Backend / Security",
    ),
    # 5. CS Fundamentals
    (
        SourceCategory.CS_FUNDAMENTALS,
        "B-Tree Indexing: How Databases Search Millions of Rows in 4 Disk Reads",
        "https://www.postgresql.org/docs/current/indexes-types.html",
        "Why sequential table scans become slow at scale and how balanced B-Tree nodes narrow down lookups logarithmically.",
        "DBMS",
    ),
    (
        SourceCategory.CS_FUNDAMENTALS,
        "Process vs Thread vs Coroutine: OS Concurrency Interview Classic",
        "https://en.wikipedia.org/wiki/Thread_(computing)",
        "Memory isolation, context-switch overhead, GIL/parallelism, and why lightweight async coroutines handle thousands of I/O connections.",
        "Operating Systems",
    ),
    (
        SourceCategory.CS_FUNDAMENTALS,
        "TCP 3-Way Handshake & Why HTTPS Adds TLS on Top",
        "https://datatracker.ietf.org/doc/html/rfc9293",
        "How SYN, SYN-ACK, and ACK establish reliable ordered connections before TLS encrypts data in transit.",
        "Computer Networks",
    ),
    (
        SourceCategory.CS_FUNDAMENTALS,
        "ACID Transactions & Isolation Levels: Dirty, Non-Repeatable, Phantom Reads",
        "https://www.postgresql.org/docs/current/transaction-iso.html",
        "Clear examples of Atomicity, Consistency, Isolation, Durability and which isolation level prevents each concurrency anomaly.",
        "DBMS",
    ),
    (
        SourceCategory.CS_FUNDAMENTALS,
        "OOPs Interview Classic: Composition vs Inheritance & SOLID Principles",
        "https://en.wikipedia.org/wiki/Composition_over_inheritance",
        "Why deep inheritance hierarchies break under change and how composition keeps backend code modular and testable.",
        "OOPs / LLD",
    ),
    # 6. Placement Preparation
    (
        SourceCategory.PLACEMENT_PREP,
        "STAR Method for HR & Behavioral Interviews: Structure Every Answer Clearly",
        "https://en.wikipedia.org/wiki/Situation,_task,_action,_result",
        "How to frame project challenges, conflicts, and ownership cleanly with Situation, Task, Action, and measurable Result.",
        "Behavioral / HR",
    ),
    (
        SourceCategory.PLACEMENT_PREP,
        "How to Think Out Loud in Technical Interviews (Even When You Are Stuck)",
        "https://github.com/jwasham/coding-interview-university",
        "Step-by-step communication framework: clarify constraints, brute force first, analyze complexity, optimize, and dry-run edge cases.",
        "Interview Strategy",
    ),
)


def get_curated_placement_candidates(limit: int = 8) -> list[TopicCandidate]:
    """Return evergreen verified IT placement prep topics tagged honestly as general_interview_prep."""
    now = datetime.now(timezone.utc)
    items: list[TopicCandidate] = []
    for cat, title, url, summary, pattern in PLACEMENT_SEED_BANK[:limit]:
        items.append(
            TopicCandidate(
                source_id="placement_curated_bank",
                source_name="IT Placement Verified Concept Bank",
                category=cat,
                title=title,
                url=url,
                published_at=now,
                summary=summary,
                raw_metadata={
                    "evergreen": True,
                    "evidence_type": "general_interview_prep",
                    "interview_pattern": pattern,
                    "is_placement_bank": True,
                },
            )
        )
    return items
