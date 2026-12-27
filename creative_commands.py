"""Voice/text command adapters for Jarvis's creative, animation and companion features.

All creation happens under the configured Jarvis workspace. External application
launch and generated-script execution require an explicit confirmation.
"""
import json
import re
from pathlib import Path

from config import WORKSPACE
import animation_studio
import companion
import creative_builder
import creative_studio
import world_calendar


def _slug(value):
    value = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(value or "").strip()).strip("-").lower()
    if not value:
        raise ValueError("Give the project a name.")
    return value[:64]


def _approved(question):
    # Read the live callback from tools.py so PC and phone agent approval policy
    # stays centralized instead of creating a second approval mechanism.
    import tools
    callback = getattr(tools, "confirm_callback", None)
    return bool(callback and callback(question))


def tell_jarvis_joke():
    """Tell a joke."""
    return companion.tell_joke()


def cheer_user_up():
    """Offer encouragement or a supportive response."""
    return companion.cheer_up()


def list_holiday_countries():
    """List supported countries for public-holiday lookup."""
    rows = world_calendar.available_countries()
    return "\n".join(f"{row['code']} — {row['name']}" for row in rows[:250]) or "No countries were returned."


def get_country_holidays(country_code, year):
    """Get public holidays for a two-letter country code and year, for example US and 2027."""
    rows = world_calendar.public_holidays(country_code, year)
    return world_calendar.describe_holidays(rows)


def get_worldwide_upcoming_holidays():
    """Get upcoming public holidays reported worldwide."""
    return world_calendar.describe_holidays(world_calendar.worldwide_upcoming(), limit=50)


def discover_creative_applications():
    """Check which supported 3D, CAD, level-design and animation applications are installed."""
    rows = creative_studio.discover_tools()
    rows += animation_studio.discover_animation_tools()
    return "\n".join(
        f"- {row['id']}: {'installed (' + str(row.get('command')) + ')' if row['installed'] else 'not detected'} — {row['role']}"
        for row in rows
    )


def explain_creative_workflow(task):
    """Recommend a workflow and suitable 3D modeling, animation or level-design applications."""
    return creative_studio.workflow_guide(task) + "\n\nAnimation workflow:\n- " + "\n- ".join(
        animation_studio.recommend_animation_workflow(task)
    )


def launch_creative_application(tool_id, project_path=""):
    """Open an installed creative application after asking the user for approval."""
    question = f"Open {tool_id}" + (f" with {project_path}" if project_path else "") + "?"
    approved = _approved(question)
    return creative_studio.launch_tool(tool_id, project_path or None, approved=approved)


def create_character_animation(character_name="Jarvis Character", actions=None, project_name=""):
    """Create editable character and animation source files inside the Jarvis workspace."""
    label = project_name or (str(character_name) + "-animation")
    parent = (WORKSPACE / "creative_projects").resolve()
    parent.mkdir(parents=True, exist_ok=True)
    base = (parent / _slug(label)).resolve()
    if parent not in base.parents:
        raise ValueError("Project path must stay inside the creative workspace.")
    candidate = base
    index = 2
    while candidate.exists():
        candidate = parent / f"{base.name}-{index}"
        index += 1
    result = creative_builder.create_character_animation_project(
        str(candidate), character_name=character_name, actions=actions
    )
    return json.dumps(result, indent=2)


def build_character_animation_with_blender(character_name="Jarvis Character", actions=None, project_name=""):
    """Create a character animation project and execute Blender only after explicit approval."""
    label = project_name or (str(character_name) + "-animation")
    parent = (WORKSPACE / "creative_projects").resolve()
    parent.mkdir(parents=True, exist_ok=True)
    base = (parent / _slug(label)).resolve()
    if parent not in base.parents:
        raise ValueError("Project path must stay inside the creative workspace.")
    candidate = base
    index = 2
    while candidate.exists():
        candidate = parent / f"{base.name}-{index}"
        index += 1
    approved = _approved(f"Run Blender to generate the 3D character and animation files in {candidate}?")
    result = creative_builder.create_character_animation_project(
        str(candidate), character_name=character_name, actions=actions, run_blender=approved
    )
    return json.dumps(result, indent=2)


TOOLS = {
    "tell_jarvis_joke": tell_jarvis_joke,
    "cheer_user_up": cheer_user_up,
    "list_holiday_countries": list_holiday_countries,
    "get_country_holidays": get_country_holidays,
    "get_worldwide_upcoming_holidays": get_worldwide_upcoming_holidays,
    "discover_creative_applications": discover_creative_applications,
    "explain_creative_workflow": explain_creative_workflow,
    "launch_creative_application": launch_creative_application,
    "create_character_animation": create_character_animation,
    "build_character_animation_with_blender": build_character_animation_with_blender,
}
