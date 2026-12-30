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
    table.insert(tracks[placed.trackIndex].items, {GetStart = function() return a end, GetEnd = function() return b end,
                                                 GetMediaPoolItem = function() return {GetClipProperty = function() return "" end} end})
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

-- following: shot 13 cut in at its frame 100, zoomed, below the chat tracks
local function clip(path, start, stop, offset)
  return {GetStart = function() return start end, GetEnd = function() return stop end,
          GetLeftOffset = function() return offset end,
          GetProperty = function(_, k) return ({ZoomX = 1.5, Pan = 30, Tilt = -20})[k] end,
          GetMediaPoolItem = function() return path and {GetClipProperty = function() return path end} end}
end
assert(#M.who(resolve) == 1)
tracks[1].items = {clip("X:\\films\\shot_13.mp4", 180100, 180400, 100)}
local names = M.who(resolve)
assert(#names == 5 and names[2] == "White shirt" and names[3] == "Purple hoodie")
local shot = M.shot_at(timeline, 180110, 50)
assert(shot.frame == 110 and shot.view[1] == 1.5 and shot.view[3] == -20)
ok, say = M.add(resolve, "Follow me", "yellow", "wave", 0.2, "Purple hoodie")
assert(ok, say)
assert(not M.add(resolve, "x", "yellow", "none", 0.2, "Boar"))
tracks[1].items = {clip(nil, 180100, 180400, 0)}          -- a Fusion clip has no file
ok, say = M.add(resolve, "x", "yellow", "none", 0.2, "Purple hoodie")
assert(not ok and say:find("Fusion"))

-- the window: every box it uses exists, the list fills, Add with no text complains
tracks[1].items = {clip("X:\\films\\shot_13.mp4", 180100, 180400, 100)}
local boxes, tree = {}, nil
local ui = setmetatable({}, {__index = function(_, kind)
  return function(_, t)
    if type(t) ~= "table" then t = {} end
    t.kind, t.list = kind, {}
    t.AddItem = function(self, v) table.insert(self.list, v) end
    t.Clear = function(self) self.list = {} end
    if t.ID then assert(not boxes[t.ID]); boxes[t.ID] = t end
    return t
  end
end})
local win = {On = setmetatable({}, {__index = function(t, k) local v = {}; rawset(t, k, v); return v end}),
             GetItems = function() return boxes end, Show = function() end, Hide = function() end}
local disp = {AddWindow = function(_, _, t) tree = t; return win end, ExitLoop = function() end}
function disp.RunLoop()
  assert(#boxes.Who.list == 5 and #boxes.Color.list > 5 and #boxes.Motion.list > 3)
  boxes.Text.Text, boxes.Color.CurrentText, boxes.Motion.CurrentText = "", "yellow", "none"
  win.On.Add.Clicked()
  assert(boxes.Status.Text ~= "" and not boxes.Status.Text:find("Error"), boxes.Status.Text)
end
M.open(resolve, {UIManager = ui}, {UIDispatcher = function() return disp end})
assert(tree.kind == "HGroup" and #tree == 3 and #tree[2] == 8)
print("panel ok")
