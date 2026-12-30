-- Checks panel.lua against a stand-in for Resolve:
--   "Z:/Davinchi Resolve 18.6/fuscript.exe" -l lua post/chat/test_panel.lua
local M = dofile("X:/film-project/post/chat/panel.lua")
assert(M.frame_of("01:00:02:10", 50) == 180110)
assert(M.frame_of("nonsense", 50) == nil)

assert(M.reading_time("Hi") == 3)
assert(M.reading_time("wave:red:Hi") == 3)
assert(M.reading_time(("ж"):rep(70)) == 7)

local tracks, placed, imported = {{name = "Video 1", items = {}}}, nil, nil
local timeline = {
  GetSetting = function(_, k) return ({timelineFrameRate = "50", timelineResolutionWidth = "1920", timelineResolutionHeight = "1080"})[k] end,
  GetCurrentTimecode = function() return "01:00:02:10" end,
  GetTrackCount = function() return #tracks end,
  GetTrackName = function(_, _, i) return tracks[i].name end,
  SetTrackName = function(_, _, i, n) tracks[i].name = n end,
  -- the real Resolve puts a number called __flags into its lists
  AddTrack = function() tracks[#tracks + 1] = {name = "?", items = {__flags = 2097152}}; return true end,
  GetItemListInTrack = function(_, _, i) return tracks[i].items end,
}
local pool = {
  ImportMedia = function(_, l) imported = l[1]; return {{SetClipProperty = function() end}} end,
  AppendToTimeline = function(_, l)
    placed = l[1]
    local a, b = placed.recordFrame, placed.recordFrame + placed.endFrame + 1
    table.insert(tracks[placed.trackIndex].items, {GetStart = function() return a end, GetEnd = function() return b end})
    return {{}}
  end,
}
local project = {GetCurrentTimeline = function() return timeline end, GetMediaPool = function() return pool end}
local resolve = {GetProjectManager = function() return {GetCurrentProject = function() return project end} end}

assert(not M.add(resolve, "  ", "yellow", "none", 1))
local ok, say = M.add(resolve, 'Он сказал "100%" & left', "red", "wave", 0.2)
assert(ok, say)
assert(tracks[2].name == "Chat" and placed.trackIndex == 2 and placed.recordFrame == 180110 and placed.endFrame == 9)
assert(io.open(imported.FilePath:format(9 + 20 * 50), "rb"), "last picture missing")
ok, say = M.add(resolve, "second line at the same time", "yellow", "none", 0.2)
assert(ok and tracks[3].name == "Chat 2" and placed.trackIndex == 3, say)
ok, say = M.add(resolve, ("word "):rep(14), "glow1", "slide", 0)
assert(ok and placed.endFrame == 349, say)
print("panel ok")
