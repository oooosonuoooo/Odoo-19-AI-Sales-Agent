#!/usr/bin/env python3
"""Atomic multi-agent coordination helper using fcntl file locking."""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any

DEFAULT_COORD_DIR = Path.home() / "Projects" / "Odoo-19-AI-Sales-Agent-coord"


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


@contextmanager
def coord_lock(coord_dir: Path):
    coord_dir.mkdir(parents=True, exist_ok=True)
    lock_path = coord_dir / ".coord.lock"
    with open(lock_path, "a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: Any) -> None:
    atomic_write_text(path, json.dumps(data, indent=2, sort_keys=False) + "\n")


def render_agent_registry_md(state: dict[str, Any]) -> str:
    lines = [
        "# Agent Registry",
        "",
        f"Updated: `{state.get('updated_at', now_iso())}`",
        "",
        "| Agent ID | Platform | Status | Role / Responsibility | Branch / Worktree | Assigned Tasks | Last Heartbeat |",
        "|---|---|---|---|---|---|---|",
    ]
    for agent_id, info in state.get("agents", {}).items():
        tasks = ", ".join(info.get("assigned_tasks", [])) or "-"
        lines.append(
            f"| `{agent_id}` | {info.get('platform', '-')} | **{info.get('status', 'AVAILABLE')}** | "
            f"{info.get('responsibility', '-')} | `{info.get('branch', 'main')}` | {tasks} | "
            f"`{info.get('last_activity', '-')}` |"
        )
    lines.append("")
    lease = state.get("coordinator_lease", {})
    lines.extend([
        "## Dynamic Coordinator Lease",
        "",
        f"- **Coordinator**: `{lease.get('agent_id', 'UNASSIGNED')}`",
        f"- **Acquired At**: `{lease.get('acquired_at', '-')}`",
        f"- **Expires At**: `{lease.get('expires_at', '-')}`",
        f"- **Heartbeat**: `{lease.get('heartbeat_at', '-')}`",
        "",
    ])
    return "\n".join(lines)


def render_task_board_md(tasks_state: dict[str, Any]) -> str:
    lines = [
        "# Task Board",
        "",
        f"Updated: `{tasks_state.get('updated_at', now_iso())}`",
        "",
        "| Task ID | Priority | Status | Owner | Dependencies | Description | Verification |",
        "|---|---|---|---|---|---|---|",
    ]
    for tid, t in tasks_state.get("tasks", {}).items():
        deps = ", ".join(t.get("dependencies", [])) or "-"
        lines.append(
            f"| `{tid}` | {t.get('priority', 'P1')} | **{t.get('status', 'UNASSIGNED')}** | "
            f"`{t.get('owner') or '-'}` | {deps} | {t.get('description', '')} | {t.get('verification', '')} |"
        )
    lines.append("")
    return "\n".join(lines)


def cmd_register(args: argparse.Namespace) -> None:
    coord_dir = Path(args.coord_dir)
    state_file = coord_dir / "state_agents.json"
    with coord_lock(coord_dir):
        state = load_json(state_file, {"agents": {}, "coordinator_lease": {}})
        ts = now_iso()
        existing = state["agents"].get(args.agent_id, {})
        state["agents"][args.agent_id] = {
            "agent_id": args.agent_id,
            "platform": args.platform,
            "start_time": existing.get("start_time", ts),
            "capabilities": args.capabilities.split(",") if args.capabilities else existing.get("capabilities", []),
            "responsibility": args.responsibility,
            "assigned_tasks": existing.get("assigned_tasks", []),
            "branch": args.branch,
            "dependencies": existing.get("dependencies", []),
            "last_activity": ts,
            "status": args.status,
        }
        state["updated_at"] = ts
        save_json(state_file, state)
        atomic_write_text(coord_dir / "AGENT_REGISTRY.md", render_agent_registry_md(state))
    print(json.dumps({"ok": True, "agent_id": args.agent_id, "timestamp": ts}))


def cmd_claim_coordinator(args: argparse.Namespace) -> None:
    coord_dir = Path(args.coord_dir)
    state_file = coord_dir / "state_agents.json"
    with coord_lock(coord_dir):
        state = load_json(state_file, {"agents": {}, "coordinator_lease": {}})
        lease = state.get("coordinator_lease", {})
        now = dt.datetime.now(dt.timezone.utc).astimezone()
        expires_raw = lease.get("expires_at")
        active_other = False
        if lease.get("agent_id") and lease.get("agent_id") != args.agent_id and expires_raw:
            if dt.datetime.fromisoformat(expires_raw) > now:
                active_other = True
        if active_other:
            print(json.dumps({"ok": False, "reason": "lease_held", "holder": lease["agent_id"]}))
            return
        expires = now + dt.timedelta(minutes=args.ttl_minutes)
        state["coordinator_lease"] = {
            "agent_id": args.agent_id,
            "acquired_at": lease.get("acquired_at") if lease.get("agent_id") == args.agent_id else now.isoformat(timespec="seconds"),
            "heartbeat_at": now.isoformat(timespec="seconds"),
            "expires_at": expires.isoformat(timespec="seconds"),
        }
        state["updated_at"] = now.isoformat(timespec="seconds")
        save_json(state_file, state)
        atomic_write_text(coord_dir / "AGENT_REGISTRY.md", render_agent_registry_md(state))
    print(json.dumps({"ok": True, "coordinator": args.agent_id, "expires_at": expires.isoformat(timespec="seconds")}))


def cmd_claim_task(args: argparse.Namespace) -> None:
    coord_dir = Path(args.coord_dir)
    tasks_file = coord_dir / "state_tasks.json"
    agents_file = coord_dir / "state_agents.json"
    with coord_lock(coord_dir):
        tasks_state = load_json(tasks_file, {"tasks": {}})
        task = tasks_state["tasks"].get(args.task_id)
        if not task:
            raise SystemExit(f"Unknown task_id: {args.task_id}")
        current_owner = task.get("owner")
        if current_owner and current_owner != args.agent_id and task.get("status") in ("IN_PROGRESS", "DONE") and not args.force:
            print(json.dumps({"ok": False, "reason": "already_claimed", "owner": current_owner, "status": task.get("status")}))
            return
        ts = now_iso()
        task["owner"] = args.agent_id
        task["status"] = "IN_PROGRESS"
        task["claimed_at"] = ts
        task["updated_at"] = ts
        tasks_state["updated_at"] = ts
        save_json(tasks_file, tasks_state)
        atomic_write_text(coord_dir / "TASK_BOARD.md", render_task_board_md(tasks_state))

        agents_state = load_json(agents_file, {"agents": {}, "coordinator_lease": {}})
        if args.agent_id in agents_state.get("agents", {}):
            assigned = agents_state["agents"][args.agent_id].setdefault("assigned_tasks", [])
            if args.task_id not in assigned:
                assigned.append(args.task_id)
            agents_state["agents"][args.agent_id]["last_activity"] = ts
            agents_state["agents"][args.agent_id]["status"] = "WORKING"
            save_json(agents_file, agents_state)
            atomic_write_text(coord_dir / "AGENT_REGISTRY.md", render_agent_registry_md(agents_state))
    print(json.dumps({"ok": True, "task_id": args.task_id, "owner": args.agent_id, "timestamp": ts}))


def cmd_update_task(args: argparse.Namespace) -> None:
    coord_dir = Path(args.coord_dir)
    tasks_file = coord_dir / "state_tasks.json"
    with coord_lock(coord_dir):
        tasks_state = load_json(tasks_file, {"tasks": {}})
        task = tasks_state["tasks"].get(args.task_id)
        if not task:
            raise SystemExit(f"Unknown task_id: {args.task_id}")
        ts = now_iso()
        task["status"] = args.status
        task["updated_at"] = ts
        if args.notes:
            task["notes"] = args.notes
        if args.status == "DONE":
            task["completed_at"] = ts
        tasks_state["updated_at"] = ts
        save_json(tasks_file, tasks_state)
        atomic_write_text(coord_dir / "TASK_BOARD.md", render_task_board_md(tasks_state))
    print(json.dumps({"ok": True, "task_id": args.task_id, "status": args.status, "timestamp": ts}))


def cmd_post_message(args: argparse.Namespace) -> None:
    coord_dir = Path(args.coord_dir)
    comm_file = coord_dir / "AGENT_COMMUNICATION.md"
    with coord_lock(coord_dir):
        existing = comm_file.read_text(encoding="utf-8") if comm_file.exists() else "# Agent Communication Log\n\n"
        ts = now_iso()
        entry = (
            f"### [{ts}] `{args.agent_id}` — {args.topic}\n"
            f"- **Type**: {args.msg_type}\n"
            f"- **Message**: {args.message}\n\n"
        )
        atomic_write_text(comm_file, existing + entry)
    print(json.dumps({"ok": True, "timestamp": ts}))


def main() -> None:
    parser = argparse.ArgumentParser(description="Atomic multi-agent coordination helper")
    parser.add_argument("--coord-dir", default=str(DEFAULT_COORD_DIR))
    sub = parser.add_subparsers(dest="cmd", required=True)

    reg = sub.add_parser("register")
    reg.add_argument("--agent-id", required=True)
    reg.add_argument("--platform", required=True)
    reg.add_argument("--capabilities", default="")
    reg.add_argument("--responsibility", required=True)
    reg.add_argument("--branch", default="main")
    reg.add_argument("--status", default="WORKING")
    reg.set_defaults(func=cmd_register)

    lease = sub.add_parser("claim-coordinator")
    lease.add_argument("--agent-id", required=True)
    lease.add_argument("--ttl-minutes", type=int, default=120)
    lease.set_defaults(func=cmd_claim_coordinator)

    ct = sub.add_parser("claim-task")
    ct.add_argument("--agent-id", required=True)
    ct.add_argument("--task-id", required=True)
    ct.add_argument("--force", action="store_true")
    ct.set_defaults(func=cmd_claim_task)

    ut = sub.add_parser("update-task")
    ut.add_argument("--task-id", required=True)
    ut.add_argument("--status", required=True, choices=["UNASSIGNED", "IN_PROGRESS", "BLOCKED", "REVIEW", "DONE"])
    ut.add_argument("--notes", default="")
    ut.set_defaults(func=cmd_update_task)

    pm = sub.add_parser("post-message")
    pm.add_argument("--agent-id", required=True)
    pm.add_argument("--topic", required=True)
    pm.add_argument("--msg-type", default="STATUS")
    pm.add_argument("--message", required=True)
    pm.set_defaults(func=cmd_post_message)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
