import QtQuick
import qs.Commons

PanelSlider {
  id: slider

  required property real percentScale
  property int lastDragPercent: -1

  onDraggingChanged: lastDragPercent = dragging ? Math.round(value * percentScale) : -1

  Connections {
    target: slider

    function onMoved(value) {
      // PanelSlider emits moved for clicks, drags and wheel steps.
      var percent = Math.round(value * slider.percentScale)
      if (!slider.dragging || percent !== slider.lastDragPercent)
        Haptics.play("tick", "sliders")
      slider.lastDragPercent = percent
    }
  }
}
