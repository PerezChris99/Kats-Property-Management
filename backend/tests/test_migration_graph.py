from pathlib import Path
import re


VERSIONS = Path(__file__).resolve().parents[1] / "migrations" / "versions"


def _load_revision_graph():
    graph = {}
    for path in VERSIONS.glob("*.py"):
        source = path.read_text(encoding="utf-8")
        revision = re.search(r'^revision\s*=\s*["\']([^"\']+)["\']', source, re.M)
        down = re.search(r'^down_revision\s*=\s*(.+)$', source, re.M)
        if not revision or not down:
            continue
        raw = down.group(1).strip()
        if raw == "None":
            parents = ()
        elif raw.startswith("("):
            parents = tuple(re.findall(r'["\']([^"\']+)["\']', raw))
        else:
            parent = re.match(r'["\']([^"\']+)["\']', raw)
            parents = (parent.group(1),) if parent else ()
        graph[revision.group(1)] = parents
    return graph


def test_migration_revision_graph_has_one_head_and_no_missing_parents():
    graph = _load_revision_graph()
    assert graph, "No migration revisions found"
    all_parents = {parent for parents in graph.values() for parent in parents}
    missing = sorted(parent for parent in all_parents if parent not in graph)
    assert not missing, f"Migration parents are missing: {missing}"
    heads = sorted(revision for revision in graph if revision not in all_parents)
    assert heads == ["0049_merge_client_revision_heads"], (
        f"Expected one migration head, got {heads}"
    )


def test_parallel_client_migrations_are_joined_by_explicit_merge():
    graph = _load_revision_graph()
    assert graph["0049_merge_client_revision_heads"] == (
        "0048_efris_payment_receipts",
        "0048_payment_reason_type",
    )


def test_migration_ci_step_is_present_in_quality_workflow():
    workflow = (VERSIONS.parents[2] / ".github" / "workflows" / "quality-checks.yml").read_text()
    assert "Validate Alembic migration graph on SQLite" in workflow
    assert "flask --app wsgi:app db --directory migrations upgrade" in workflow
