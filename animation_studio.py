"""Animation and motion-design workflow discovery for Jarvis.

Detect optional desktop tools and recommend a production path. This module
never downloads software or executes generated scripts.
"""
import shutil

TOOLS = {
 "blender":{"commands":["blender"],"formats":["blend","glb","gltf","fbx","abc"],"role":"3D character animation, rigging, keyframes, constraints, motion paths, physics, procedural motion, Grease Pencil and VFX"},
 "godot":{"commands":["godot","godot4"],"formats":["tscn","scn","glb","gltf"],"role":"real-time game animation trees, state machines, blend spaces, skeletal animation, particles and cutscenes"},
 "opentoonz":{"commands":["opentoonz"],"formats":["tnz","tlv","tif","png","mp4"],"role":"traditional 2D cel animation, cleanup, ink and paint, exposure sheets and compositing"},
 "synfig":{"commands":["synfig"],"formats":["sif","sifz","svg","png","gif"],"role":"vector tweening, bone rigs, cut-out animation and motion graphics"},
 "krita":{"commands":["krita"],"formats":["kra","ora","png","gif","mp4"],"role":"painted frame-by-frame animation, onion skinning and storyboards"},
 "pencil2d":{"commands":["pencil2d"],"formats":["pclx","png","gif","mp4"],"role":"hand-drawn raster/vector frame-by-frame animation"},
 "tahoma2d":{"commands":["tahoma2d"],"formats":["tnz","tlv","png","mp4"],"role":"2D production, cut-out animation, stop motion and compositing"},
 "natron":{"commands":["natron"],"formats":["ntp","exr","png","mov"],"role":"node-based compositing, tracking, keying, rotoscoping and VFX"},
 "audacity":{"commands":["audacity"],"formats":["aup3","wav","flac","mp3"],"role":"voice recording, cleanup, sound effects and audio preparation"},
}

def discover_animation_tools():
    result=[]
    for key,item in TOOLS.items():
        command=next((x for x in item["commands"] if shutil.which(x)),None)
        result.append({"id":key,"installed":bool(command),"command":command,"role":item["role"],"formats":item["formats"]})
    return result

def recommend_animation_workflow(task):
    text=str(task or "").lower()
    if any(x in text for x in ("walk cycle","run cycle","jump","idle","turn","character","3d rig","skeletal")):
        return ["Create or import the character mesh and UVs in Blender.","Build a clean armature, weight-paint and validate deformations.","Animate idle, walk/run, jump, fall, turn and action cycles with root-motion conventions.","Export glTF/GLB and verify skeleton, clips, scale and materials in Godot.","Create an AnimationTree state machine, transitions, blend spaces and gameplay triggers."]
    if any(x in text for x in ("2d","hand drawn","cel","frame by frame","sprite")):
        return ["Choose Krita/Pencil2D for hand-drawn frames, OpenToonz for a full cel pipeline, or Synfig for vector tweening and bone rigs.","Create a timed exposure sheet, onion-skin review and consistent frame dimensions.","Export a sprite sheet or image sequence and define frame names, pivots and timing.","Import into the target engine and test animation playback at target frame rates."]
    if any(x in text for x in ("particle","vfx","visual effect","explosion","smoke","magic","shader")):
        return ["Build the effect in Blender or the target engine using particles, geometry nodes, simulations or shaders.","Create LOD and performance budgets; expose parameters for color, lifetime, speed and density.","Export reusable textures/meshes and implement the runtime effect in Godot.","Test readability, collision interaction, frame time and accessibility options."]
    if any(x in text for x in ("lip sync","dialogue","talk","facial","expression")):
        return ["Prepare phoneme/viseme shapes and facial controls on the character rig.","Align voice audio and phoneme timing; provide manual correction controls.","Drive blend shapes or bones from the dialogue timeline in Blender, then export clips to Godot.","Test expressions, eye direction, jaw deformation and timing at normal playback speed."]
    if any(x in text for x in ("motion capture","mocap","retarget")):
        return ["Capture or import motion with consent and a compatible BVH/FBX source.","Clean foot sliding, root motion, joint limits and timing in Blender.","Retarget to the destination skeleton and verify proportions and contact poses.","Export and validate the motion clip in the target engine."]
    if any(x in text for x in ("cutscene","cinematic","camera")):
        return ["Storyboard shots and define duration, camera, action and dialogue beats.","Animate camera and character actions in Blender or Godot.","Add audio, transitions, particles and compositing; keep gameplay skippable where appropriate.","Test camera cuts, subtitles, timing and recovery if the scene is interrupted."]
    return ["Identify whether the task is 2D, 3D, skeletal, frame-by-frame, motion graphics, mocap, facial/lip-sync or VFX.","Select the appropriate installed authoring tool and target runtime.","Create source assets, export in a documented interchange format, then validate in the destination app."]
