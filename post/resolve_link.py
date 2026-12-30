"""Talk to the running DaVinci Resolve Studio.

    py -3.10 post/resolve_link.py          what is open: project, clips, timeline

Only reads. In other scripts: from resolve_link import connect
Python 3.10 only: the library of Resolve 18.6 crashes Python 3.11 and 3.12.
Resolve must allow it: Preferences > System > General >
"External scripting using" = Local.
"""
import os
import sys

RESOLVE = r"Z:\Davinchi Resolve 18.6"
MODULES = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules"


def connect():
    if sys.version_info[:2] != (3, 10):
        raise SystemExit("Run this with Python 3.10: py -3.10 ...")
    os.environ["RESOLVE_SCRIPT_LIB"] = os.path.join(RESOLVE, "fusionscript.dll")
    sys.path.append(MODULES)
    import DaVinciResolveScript as dvr
    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        raise SystemExit("Resolve does not answer. Is it open, and is Preferences > System > "
                         "General > 'External scripting using' set to Local?")
    return resolve


def show_folder(folder, depth=0):
    print("  " * depth + f"[{folder.GetName()}]")
    for clip in folder.GetClipList() or []:
        p = clip.GetClipProperty()
        print("  " * depth + f"  {clip.GetName()}  {p.get('Type')}  {p.get('Resolution')}  "
              f"{p.get('FPS')} fps  {p.get('Frames')} frames")
    for sub in folder.GetSubFolderList() or []:
        show_folder(sub, depth + 1)


def status():
    resolve = connect()
    print(resolve.GetProductName(), resolve.GetVersionString(), "page:", resolve.GetCurrentPage())
    project = resolve.GetProjectManager().GetCurrentProject()
    if not project:
        return print("no project open")
    print("project:", project.GetName(), " timelines:", project.GetTimelineCount())
    show_folder(project.GetMediaPool().GetRootFolder())
    tl = project.GetCurrentTimeline()
    if not tl:
        return print("no timeline open")
    print("timeline:", tl.GetName(), tl.GetSetting("timelineResolutionWidth"), "x",
          tl.GetSetting("timelineResolutionHeight"), tl.GetSetting("timelineFrameRate"), "fps")
    for kind in ("video", "audio"):
        for n in range(1, tl.GetTrackCount(kind) + 1):
            for item in tl.GetItemListInTrack(kind, n) or []:
                print(f"  {kind} {n}: {item.GetName()}  {item.GetStart()}-{item.GetEnd()}")


if __name__ == "__main__":
    status()
