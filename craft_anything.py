"""Unified Craft Anything workflow: analyze an owned project, then rebuild it.

This composes Jarvis's existing Re-engineer and Re-craft tools. It stores
one shared blueprint so either tool can continue the same project later.
"""
import os

import recraft
import reengineer


def craft_anything(action="analyze", name="", description="", file_list="",
                   path="", theme="bear", brief=""):
    """Analyze an app, build a fresh app from its saved blueprint, or inspect an APK/source ZIP."""
    chosen = str(action or "analyze").strip().lower()

    if chosen in ("analyze", "analyse"):
        if not str(description or "").strip() and not str(file_list or "").strip():
            return ("Tell me what the app should do, or paste its project file list. "
                    "I can turn that into a blueprint and a fresh rebuild plan.")
        result = reengineer.reengineer(
            action="analyze", name=name, file_list=file_list, description=description
        )
        blueprint = reengineer.load_last_blueprint()
        if blueprint is not None:
            recraft.save_last_blueprint(blueprint)
        return result + "\n\nCraft Anything saved the shared blueprint for the build step."

    if chosen == "build":
        return recraft.recraft(
            action="build", path="", name=name, theme=theme, brief=brief
        )

    if chosen == "inspect":
        if not str(path or "").strip():
            return "Give me the APK or source ZIP path you want to inspect."
        return recraft.recraft(action="inspect", path=path)

    return "Choose analyze, inspect or build."


TOOLS = {"craft_anything": craft_anything}
