"""Discover and safely launch optional 3D modeling and level-design applications."""
import shutil, subprocess

TOOLS = {
 "blender":{"commands":["blender"],"formats":["blend","obj","fbx","glb","gltf","stl"],"role":"artistic modeling, sculpting, UVs, rigging, animation, rendering, Geometry Nodes"},
 "freecad":{"commands":["freecad","FreeCAD"],"formats":["FCStd","step","stp","iges","stl"],"role":"parametric CAD, engineering parts and assemblies"},
 "openscad":{"commands":["openscad","OpenSCAD"],"formats":["scad","stl","off"],"role":"script-defined parametric solids and CSG"},
 "blockbench":{"commands":["blockbench"],"formats":["bbmodel","glb","gltf","obj"],"role":"voxel and low-poly game models with texture painting"},
 "godot":{"commands":["godot","godot4"],"formats":["tscn","scn","glb","gltf"],"role":"scene assembly, game logic, playable levels and tests"},
 "trenchbroom":{"commands":["trenchbroom"],"formats":["map","obj"],"role":"3D brush blockouts and level geometry"},
 "material-maker":{"commands":["material-maker"],"formats":["png","exr"],"role":"procedural PBR material authoring"},
 "tiled":{"commands":["tiled"],"formats":["tmx","tmj","json"],"role":"2D tilemaps and object layers"},
 "ldtk":{"commands":["ldtk"],"formats":["ldtk","json"],"role":"entity-driven 2D levels and auto-layers"},
}

def discover_tools():
    result=[]
    for key,item in TOOLS.items():
        command=next((x for x in item["commands"] if shutil.which(x)),None)
        result.append({"id":key,"installed":bool(command),"command":command,"role":item["role"],"formats":item["formats"]})
    return result

def launch_tool(tool_id,project_path=None,approved=False):
    key=str(tool_id or "").strip().lower()
    if key not in TOOLS: raise ValueError("Unknown creative tool; discover supported tools first.")
    if not approved: return {"launched":False,"reason":"User approval is required before opening an application."}
    command=next((x for x in TOOLS[key]["commands"] if shutil.which(x)),None)
    if not command: return {"launched":False,"reason":f"{key} is not installed or not available on PATH."}
    args=[command]+([str(project_path)] if project_path else [])
    subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return {"launched":True,"tool":key,"command":command}

def workflow_guide(task):
    text=str(task or "").lower()
    if any(x in text for x in ("character","sculpt","rig","animate","organic","environment","render")):
        return "Blender: model/sculpt, UV, rig, animate and render; export glTF/GLB for Godot."
    if any(x in text for x in ("mechanical","dimension","parametric","engineering","assembly")):
        return "FreeCAD for parametric engineering/CAD; OpenSCAD for reproducible script-defined solids."
    if any(x in text for x in ("voxel","low poly","pixel model","game prop","blocky")):
        return "Blockbench for low-poly/voxel assets and texture painting; export glTF/GLB."
    if any(x in text for x in ("3d level","map blockout","brush","room layout","geometry")):
        return "TrenchBroom or Godot Map Builder for brush blockouts; assemble and script the playable scene in Godot."
    if any(x in text for x in ("texture","material","pbr","surface")):
        return "Material Maker for procedural PBR materials; validate exported maps in the target engine."
    if any(x in text for x in ("2d level","tilemap","platformer","top down")):
        return "Tiled or LDtk for 2D tilemaps/entities; import TMX/JSON into the engine."
    return "Specify whether you need an artistic mesh, CAD part, game prop, material, 2D map or playable 3D level."
