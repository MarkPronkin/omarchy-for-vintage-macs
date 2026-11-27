import QtQuick
import TrackpadHaptics

QtObject {
  function play(effect, feature) { HapticPulse.play(effect, feature) }
}
