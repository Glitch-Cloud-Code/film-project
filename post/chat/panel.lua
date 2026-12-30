-- Chat text panel for DaVinci Resolve: Workspace > Scripts > Chat Text.
-- Type a line, choose colour and motion, press Add: the line is drawn by
-- chat_text.py and put at the playhead on a video track called "Chat".
-- Runs inside Resolve, so external scripting can stay off.

local ROOT = "X:/film-project/post/chat/"
local PYTHON = "C:/Python311/python.exe"
local COLORS = {"yellow", "white", "cyan", "red", "green", "purple", "flash1", "flash2", "flash3",
                "glow1", "glow2", "glow3", "rainbow"}
local MOTIONS = {"none", "wave", "wave2", "shake", "scroll", "slide"}

local NOBODY = "nobody (middle)"

local M = {}

local function read(path)
  local f = io.open(path, "rb")
  if not f then return nil end
  local s = f:read("*a"); f:close()
  return s
end

function M.frame_of(timecode, fps)
  local h, m, s, f = timecode:match("(%d+)[:;](%d+)[:;](%d+)[:;](%d+)")
  if not h then return nil end
  return ((tonumber(h) * 60 + tonumber(m)) * 60 + tonumber(s)) * math.floor(fps + 0.5) + tonumber(f)
end

-- a video track called Chat, Chat 2, ... that is empty from first to last
function M.free_track(timeline, first, last)
  local n = 1
  while true do
    local name = n == 1 and "Chat" or "Chat " .. n
    local index
    for i = 1, timeline:GetTrackCount("video") do
      if timeline:GetTrackName("video", i) == name then index = i end
    end
    if not index then
      if not timeline:AddTrack("video") then return nil end
      index = timeline:GetTrackCount("video")
      timeline:SetTrackName("video", index, name)
      return index
    end
    local free = true
    for _, item in ipairs(timeline:GetItemListInTrack("video", index) or {}) do   -- not pairs: Resolve adds a number, __flags
      if item:GetStart() < last and item:GetEnd() > first then free = false end
    end
    if free then return index end
    n = n + 1
  end
end

-- people whose head paths we know: film name -> list of {name, heads, first, last}
function M.index()
  local films = {}
  for line in (read(ROOT .. "heads/index.txt") or ""):gmatch("[^\r\n]+") do
    local film, heads, name, first, last = line:match("^([^\t]+)\t([^\t]+)\t([^\t]+)\t(%d+)\t(%d+)$")
    if film then
      films[film] = films[film] or {}
      table.insert(films[film], {name = name, heads = heads, first = tonumber(first), last = tonumber(last)})
    end
  end
  return films
end

-- the topmost of our shots under the playhead: its people, the frame of the
-- film there (they run at 50 fps) and the clip's own zoom, pan and tilt
function M.shot_at(timeline, at, fps)
  local films = M.index()
  for t = timeline:GetTrackCount("video"), 1, -1 do
    for _, item in ipairs(timeline:GetItemListInTrack("video", t) or {}) do
      if item:GetStart() <= at and at < item:GetEnd() then
        local media = item:GetMediaPoolItem()
        local path = media and media:GetClipProperty("File Path") or ""
        local people = type(path) == "string" and films[path:match("[^/\\]+$") or ""]
        if people then
          local function own(key, otherwise) return tonumber(item:GetProperty(key)) or otherwise end
          return {people = people, frame = (item:GetLeftOffset() + at - item:GetStart()) * 50 / fps,
                  view = {own("ZoomX", 1), own("Pan", 0), own("Tilt", 0)}}
        end
      end
    end
  end
end

-- names for the Follow list at the playhead
function M.who(resolve)
  local names = {NOBODY}
  local project = resolve:GetProjectManager():GetCurrentProject()
  local timeline = project and project:GetCurrentTimeline()
  local fps = timeline and tonumber(timeline:GetSetting("timelineFrameRate"))
  local at = fps and M.frame_of(timeline:GetCurrentTimecode() or "", fps)
  local shot = at and M.shot_at(timeline, at, fps)
  for _, p in ipairs(shot and shot.people or {}) do
    if p.first <= shot.frame and shot.frame <= p.last then names[#names + 1] = p.name end
  end
  return names
end

-- draws the line; gives folder and number of pictures, or nil and the reason
function M.draw(text, color, motion, seconds, fps, w, h, follow)
  local dir = ROOT .. "clips/" .. os.date("%Y%m%d_%H%M%S") .. "_" .. math.random(1000, 9999)
  local note, log = dir .. ".txt", dir .. ".log"
  local f, why = io.open(note, "wb")
  if not f then return nil, "cannot write " .. tostring(why) end
  f:write(text); f:close()
  -- only our own words and numbers go on the command line, never the text
  local extra = follow and string.format('--heads "%sheads/%s" --person "%s" --start %g --view %g %g %g',
    ROOT, follow.heads, follow.name, follow.frame, unpack(follow.view)) or ""
  os.execute(string.format('""%s" "%schat_text.py" --textfile "%s" --color %s --motion %s --seconds %g --fps %g --size %d %d %s --out "%s" > "%s" 2>&1"',
    PYTHON, ROOT, note, color, motion, seconds, fps, w, h, extra, dir, log))
  local count = tonumber(read(dir .. "/count.txt") or "")
  if not count then return nil, "drawing failed, see " .. log end
  os.remove(log)
  return dir, count
end

-- time to read a line: 2 s to notice it plus 14 letters a second, at least 3 s
function M.reading_time(text)
  text = text:gsub("^[%a%d]+:%s*", ""):gsub("^[%a%d]+:%s*", "")
  local _, letters = text:gsub("[^\128-\191]", "")   -- UTF-8 letters, not bytes
  return math.min(math.max(3, math.ceil((2 + letters / 14) * 2) / 2), 60)
end

-- seconds 0 = by the length of the text
function M.add(resolve, text, color, motion, seconds, person)
  if not text:match("%S") then return false, "Type a line first." end
  if not seconds or seconds < 0 or seconds > 60 then return false, "Seconds: 0 to 60." end
  if seconds == 0 then seconds = M.reading_time(text) end
  local project = resolve:GetProjectManager():GetCurrentProject()
  local timeline = project and project:GetCurrentTimeline()
  if not timeline then return false, "Open a timeline first." end
  local fps = tonumber(timeline:GetSetting("timelineFrameRate"))
  local w = tonumber(timeline:GetSetting("timelineResolutionWidth"))
  local h = tonumber(timeline:GetSetting("timelineResolutionHeight"))
  local at = M.frame_of(timeline:GetCurrentTimecode() or "", fps or 0)
  if not (fps and w and h and at) then return false, "Cannot read the playhead. Go to the Edit page." end

  local follow
  if person and person ~= NOBODY then
    local shot = M.shot_at(timeline, at, fps)
    if not shot then return false, "No shot of ours under the playhead. A Fusion clip hides it: put the plain shot there." end
    for _, p in ipairs(shot.people) do
      if p.name == person and p.first <= shot.frame and shot.frame <= p.last then
        follow = {heads = p.heads, name = p.name, frame = shot.frame, view = shot.view}
      end
    end
    if not follow then return false, person .. " is not in the picture here. Press Who is here?" end
  end

  local dir, count = M.draw(text, color, motion, seconds, fps, w, h, follow)
  if not dir then return false, count end
  local pool = project:GetMediaPool()
  local clips = pool:ImportMedia({{FilePath = dir .. "/chat_%04d.png", StartIndex = 0, EndIndex = count - 1}})
  local clip = clips and clips[1]
  if not clip then return false, "Resolve did not import " .. dir end
  clip:SetClipProperty("Clip Name", text)
  local shown = math.max(math.floor(seconds * fps + 0.5), 1)   -- the rest is spare, to drag out
  local track = M.free_track(timeline, at, at + shown)
  if not track then return false, "Cannot add a video track." end
  local items = pool:AppendToTimeline({{mediaPoolItem = clip, startFrame = 0, endFrame = shown - 1,
                                        mediaType = 1, trackIndex = track, recordFrame = at}})
  if not (items and items[1]) then return false, "The clip is in the media pool, but not on the timeline." end
  return true, string.format("Added on V%d, %g s. Drag its end to show it longer.", track, seconds)
end

function M.open(resolve, fu, bmd)
  local ui = fu.UIManager
  local disp = bmd.UIDispatcher(ui)
  -- one row: a name in a column of fixed width, then the controls
  local function row(name, ...)
    return ui:HGroup{Weight = 0, Spacing = 8,
      ui:Label{Text = name, Weight = 0, MinimumSize = {60, 28}, MaximumSize = {60, 28},
               Alignment = {AlignLeft = true, AlignVCenter = true}}, ...}
  end
  local field, button, most = {80, 28}, {120, 28}, {2000, 28}     -- boxes keep their height
  local win = disp:AddWindow({ID = "ChatText", WindowTitle = "Chat Text", Geometry = {200, 200, 460, 330},
                              MinimumSize = {420, 310}},
    -- gaps, not Margin: Resolve moves the group by its Margin and cuts off the right side
    ui:HGroup{Spacing = 0, ui:HGap(8), ui:VGroup{Weight = 1, Spacing = 10,
      ui:VGap(2),
      row("Text", ui:LineEdit{ID = "Text", Weight = 1, MinimumSize = field, MaximumSize = most, PlaceholderText = "Type a line, or wave:red:Hello"}),
      row("Follow", ui:ComboBox{ID = "Who", Weight = 1, MinimumSize = field, MaximumSize = most},
          ui:Button{ID = "Look", Text = "Who is here?", Weight = 0, MinimumSize = button, MaximumSize = most}),
      row("Colour", ui:ComboBox{ID = "Color", Weight = 1, MinimumSize = field, MaximumSize = most}),
      row("Motion", ui:ComboBox{ID = "Motion", Weight = 1, MinimumSize = field, MaximumSize = most}),
      row("Seconds", ui:DoubleSpinBox{ID = "Seconds", Weight = 0, MinimumSize = field, MaximumSize = most, Value = 0, Minimum = 0, Maximum = 60, SingleStep = 0.5},
          ui:Label{Text = "0 = long enough to read", Weight = 1, Alignment = {AlignLeft = true, AlignVCenter = true}}),
      ui:Button{ID = "Add", Text = "Add at playhead", Weight = 0, MinimumSize = {120, 32}},
      ui:Label{ID = "Status", Text = "", Weight = 1, WordWrap = true, MinimumSize = {120, 40},
               Alignment = {AlignLeft = true, AlignTop = true}},
    }, ui:HGap(8)})
  local it = win:GetItems()
  for _, c in ipairs(COLORS) do it.Color:AddItem(c) end
  for _, m in ipairs(MOTIONS) do it.Motion:AddItem(m) end
  local function look()
    local before = it.Who.CurrentText
    local ran, names = pcall(M.who, resolve)
    if not ran then it.Status.Text = "Error: " .. tostring(names); names = {NOBODY} end
    it.Who:Clear()
    for i, name in ipairs(names) do
      it.Who:AddItem(name)
      if name == before then it.Who.CurrentIndex = i - 1 end
    end
    if ran then it.Status.Text = #names > 1 and (#names - 1) .. " to follow here." or "Nobody to follow at the playhead." end
  end
  look()
  win.On.Look.Clicked = look
  local function go()
    it.Status.Text = "Drawing..."
    local ran, ok, say = pcall(M.add, resolve, it.Text.Text, it.Color.CurrentText, it.Motion.CurrentText, it.Seconds.Value, it.Who.CurrentText)
    it.Status.Text = ran and say or ("Error: " .. tostring(ok))
    if ran and ok then it.Text.Text = "" end
  end
  win.On.Add.Clicked = go
  win.On.Text.ReturnPressed = go
  win.On.ChatText.Close = function() disp:ExitLoop() end
  win:Show()
  disp:RunLoop()
  win:Hide()
end

return M
