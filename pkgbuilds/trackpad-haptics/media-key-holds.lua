-- Hyprland runs both bindings on key-down, in registration order. Only the
-- second binding runs on auto-repeat. Each fresh press resets its own flag,
-- even if a modifier changed or the previous release happened in another submap.
local function bind_repeats(keys, action)
  local first = true
  local shortcut = hl.dsp.global("trackpad-haptics:" .. action)
  hl.bind(keys, function() first = true end, { locked = true, non_consuming = true })
  hl.bind(keys, function()
    if first then
      first = false
    else
      hl.dispatch(shortcut)
    end
  end, { locked = true, non_consuming = true, repeating = true })
end

for _, direction in ipairs({ "Up", "Down" }) do
  local display_key = "XF86MonBrightness" .. direction
  local keyboard_key = "XF86KbdBrightness" .. direction
  local volume_key = direction == "Up" and "XF86AudioRaiseVolume" or "XF86AudioLowerVolume"
  local suffix = "-" .. direction:lower()

  for _, modifier in ipairs({ "", "ALT + " }) do
    bind_repeats(modifier .. display_key, "display" .. suffix)
    bind_repeats(modifier .. volume_key, "volume" .. suffix)
  end
  bind_repeats(keyboard_key, "keyboard" .. suffix)
  bind_repeats("CTRL + " .. display_key, "keyboard" .. suffix)
end
