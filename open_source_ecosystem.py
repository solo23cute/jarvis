"""Curated knowledge of open-source / local-first Jarvis-style assistants.

This is research and integration guidance, not a third-party code loader. Projects
are not cloned or executed automatically; each source is reviewed for license,
dependencies, security and feature overlap before code is reused.

The companion piece is Jarvis's response style: Bold & Creative (Solo's
pick, 2026-12-31) — bold, playful, creative and free-talking, with every
safety limit unchanged. The style registry lives in personas.py; the
policy tool below speaks the same words.
"""


def open_source_ai_ecosystem():
    """Explain the open-source Jarvis-style projects and what we can reuse."""
    return (
        "Open-source and local-first assistant projects reviewed for Jarvis: "
        "OpenHoof (MIT) contributes ideas for local-first gateway, many messaging channels, "
        "skills, multi-agent routing, voice wake/talk and live canvas. Its advertised "
        "guardrail-free stance is not copied as a blanket execution policy. "
        "Ship-Systems/Jarvis (ISC) has an isolated YOLO thread design: separate model, history, "
        "workspace, read-only integrations, audit log and explicit enablement; useful for a "
        "separate creative sandbox, not an unrestricted channel into private accounts. "
        "Jarvis Workshop (MIT) demonstrates swappable model brains, voice switching, MCP, "
        "49 desktop tools, 201 role presets, memory and background coding jobs. "
        "OpenJarvis by Stanford (Apache-2.0) contributes local-first inference, model routing, "
        "on-device evaluation and learning from local traces. "
        "Open.Jarvis (MIT) contributes local command routing, voice/text, provider fallback, "
        "diagnostics and privacy controls. "
        "PersonalJarvis (Apache-2.0) contributes orchestration of coding CLIs, browser/desktop "
        "agents, plugins, MCP, background work, routines and inspectable approvals. "
        "Dpungee/jarvis-local-public (Apache-2.0) contributes persistent chats, governed memory, "
        "multi-agent coordination and permission-scoped tools. "
        "Other fine-tuned model checkpoints with their guardrails removed are model choices, "
        "not complete Jarvis applications; verify publisher, license, model card, quantization, "
        "hardware needs and provenance before downloading. "
        "Jarvis's Bold & Creative response style already supports frank lawful creative work, "
        "mature fictional themes, dark humor, direct coding help and authorized security "
        "education. A bolder tone can reduce unnecessary refusals and moralizing, but must not "
        "turn off safeguards against real-world harm, unauthorized access, exploitation or "
        "destructive actions. "
        "No upstream repository is automatically copied or installed. Ask Jarvis to show this "
        "catalog with 'open_source_ai_ecosystem'."
    )


def creative_style_policy():
    """Describe Jarvis's Bold & Creative style without weakening any boundary."""
    style_text = ""
    try:
        import personas
        style = personas.get_response_style("bold_creative")
        if style:
            style_text = style["prompt"]
    except Exception:
        style_text = ""
    if not style_text:
        style_text = (
            "Response style — Bold & Creative (Solo's pick, 2026-12-31): talk with Solo in "
            "basically any kind of way — bold, playful, creative and free-talking, with a big "
            "personality. This style changes TONE and creativity ONLY — it never changes what "
            "you are allowed to do."
        )
    return (
        style_text + " "
        "Be direct, frank, imaginative and nonjudgmental for lawful creative writing, adult "
        "fictional themes, dark humor, game violence, mature art direction, software "
        "development, reverse engineering of the user's own projects and authorized security "
        "education. Do not add generic lectures or needless warnings. Do not invent facts or "
        "claim an action was performed unless verified. Keep real-world harm, abuse, "
        "unauthorized intrusion, credential theft, malware deployment, and destructive "
        "actions outside scope. Require user approval for external side effects, publishing, "
        "purchases, deletion, account changes and privileged operations. The Bold & Creative "
        "style changes tone and permissible fictional content; it does not silently grant "
        "more computer permissions and does not change any safety limit."
    )


TOOLS = {
    "open_source_ai_ecosystem": open_source_ai_ecosystem,
    "creative_style_policy": creative_style_policy,
}
