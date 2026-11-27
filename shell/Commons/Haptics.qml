pragma Singleton

import QtQuick
import Quickshell

Singleton {
  id: root

  readonly property bool available: Quickshell.env("OMARCHY_TRACKPAD_HAPTICS") === "1"
  Loader {
    id: feedback
    source: root.available ? "file:///usr/share/trackpad-haptics/Feedback.qml" : ""
  }

  function play(effect, feature) {
    if (feedback.item) feedback.item.play(effect, feature)
  }
}
