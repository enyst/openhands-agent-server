import json
from pathlib import Path


def create_test_plugin(
    plugin_dir: Path,
    name: str = "test-plugin",
    skills: list[dict] | None = None,
    mcp_config: dict | None = None,
    hooks: dict | None = None,
):
    """Helper to create a test plugin directory."""
    manifest_dir = plugin_dir / ".plugin"
    manifest_dir.mkdir(parents=True, exist_ok=True)

    manifest = {"name": name, "version": "1.0.0", "description": f"Test plugin {name}"}
    (manifest_dir / "plugin.json").write_text(json.dumps(manifest))

    if skills:
        skills_dir = plugin_dir / "skills"
        skills_dir.mkdir(exist_ok=True)
        for skill in skills:
            skill_name = skill["name"]
            skill_content = skill["content"]
            skill_file = skills_dir / f"{skill_name}.md"
            skill_file.write_text(f"---\nname: {skill_name}\n---\n{skill_content}")

    if mcp_config:
        mcp_file = plugin_dir / ".mcp.json"
        mcp_file.write_text(json.dumps(mcp_config))

    if hooks:
        hooks_dir = plugin_dir / "hooks"
        hooks_dir.mkdir(exist_ok=True)
        hooks_file = hooks_dir / "hooks.json"
        hooks_file.write_text(json.dumps(hooks))

    return plugin_dir


def create_test_marketplace(
    marketplace_dir: Path,
    plugins: list[dict],
    name: str = "test-marketplace",
) -> Path:
    """Helper to create a test marketplace with local plugin entries."""
    manifest_dir = marketplace_dir / ".plugin"
    manifest_dir.mkdir(parents=True, exist_ok=True)

    entries = []
    for plugin in plugins:
        plugin_name = plugin["name"]
        create_test_plugin(
            marketplace_dir / "plugins" / plugin_name,
            name=plugin_name,
            skills=plugin.get("skills"),
            mcp_config=plugin.get("mcp_config"),
            hooks=plugin.get("hooks"),
        )
        entry = {
            "name": plugin_name,
            "source": plugin.get("source", f"./plugins/{plugin_name}"),
            "description": f"Test plugin {plugin_name}",
        }
        if "ref" in plugin:
            entry["ref"] = plugin["ref"]
        if "repo_path" in plugin:
            entry["repo_path"] = plugin["repo_path"]
        entries.append(entry)

    manifest = {
        "name": name,
        "owner": {"name": "Test Team"},
        "plugins": entries,
    }
    (manifest_dir / "marketplace.json").write_text(json.dumps(manifest))
    return marketplace_dir


def create_test_marketplace_with_standalone_skills(
    marketplace_dir: Path,
    skills: list[str],
    name: str = "skills-marketplace",
) -> Path:
    """Helper to create a marketplace declaring only standalone skills."""
    manifest_dir = marketplace_dir / ".plugin"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for skill_name in skills:
        skill_dir = marketplace_dir / "skills" / skill_name
        skill_dir.mkdir(parents=True, exist_ok=True)
        (skill_dir / "SKILL.md").write_text(
            f"---\nname: {skill_name}\ndescription: {skill_name} desc\n---\nbody"
        )
        entries.append({"name": skill_name, "source": f"./skills/{skill_name}"})
    manifest = {
        "name": name,
        "owner": {"name": "Test Team"},
        "plugins": [],
        "skills": entries,
    }
    (manifest_dir / "marketplace.json").write_text(json.dumps(manifest))
    return marketplace_dir
