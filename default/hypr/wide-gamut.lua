-- On Apple Silicon, wide-gamut displays like the Pro Display XDR show sRGB
-- oversaturated. macOS matches colors to the display itself, so the Mac's
-- display controller sends the panel's native gamut, and Asahi's driver has no
-- Colorspace property to tell the display the signal is sRGB instead. Have
-- Hyprland map sRGB into the gamut each display's EDID reports, which changes
-- nothing on an sRGB display. A PC signals sRGB and the display maps it, so
-- doing this there would convert twice and wash the colors out.
--
-- A workaround for the Asahi display driver: remove it once that handles color.
--
-- Every monitor rule goes through hl.monitor, from the config and from the
-- bin/ commands' hyprctl eval alike, and a rule without cm puts the display
-- back on sRGB. So wrap it. A cm chosen in hypr/monitors.lua still wins: the
-- panel's rules name the port and carry no cm, so they take the choice made
-- for that port, for the monitor's description, or for every monitor.

local paths = require("default.hypr.paths")

local chosen = {}

local function chosen_for(output)
  if chosen[output] then
    return chosen[output]
  end

  for _, monitor in ipairs(hl.get_monitors()) do
    if monitor.name == output then
      local description = monitor.description or ""
      for key, cm in pairs(chosen) do
        local prefix = key:match("^desc:(.+)$")
        if prefix and description:sub(1, #prefix) == prefix then
          return cm
        end
      end
    end
  end

  return chosen[""]
end

local asahi = o.shell_succeeds(o.shell_quote(paths.omarchy_path .. "/bin/omarchy-hw-aarch64-apple"))
local apple_panel, apple_profile
if not asahi then
  local vendor = io.open("/sys/class/dmi/id/sys_vendor")
  if vendor then
    local name = vendor:read("*l")
    vendor:close()
    if name == "Apple Inc." then
      local pipe = io.popen(o.shell_quote(paths.omarchy_path .. "/bin/omarchy-hw-apple-panel") .. " --with-profile")
      if pipe then
        apple_panel = pipe:read("*l")
        apple_profile = pipe:read("*l")
        pipe:close()
      end
    end
  end
end

if asahi or apple_panel then
  local monitor = hl.monitor

  hl.monitor = function(rule)
    if type(rule) == "table" then
      local output = rule.output or ""
      if rule.cm ~= nil or rule.icc ~= nil then
        chosen[output] = { cm = rule.cm, icc = rule.icc }
      elseif asahi or output == apple_panel then
        local preference = chosen_for(output)
        if preference then
          rule.cm, rule.icc = preference.cm, preference.icc
        elseif output == apple_panel and apple_profile then
          rule.icc = apple_profile
        else
          rule.cm = "edid"
        end
      end
    end

    return monitor(rule)
  end

  if apple_panel then
    hl.monitor({ output = apple_panel, mode = "preferred", position = "auto", scale = "auto" })
  end
end
