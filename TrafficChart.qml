import QtQuick
import qs.Commons
import qs.Commons as Commons

Canvas {
  id: chart

  property var samples: []
  property color uploadColor: Commons.Color.accent
  property color downloadColor: Commons.Color.popups.text
  property color gridColor: Qt.alpha(Commons.Color.popups.text, 0.16)

  onSamplesChanged: requestPaint()
  onUploadColorChanged: requestPaint()
  onDownloadColorChanged: requestPaint()
  onGridColorChanged: requestPaint()
  onWidthChanged: requestPaint()
  onHeightChanged: requestPaint()

  onPaint: {
    const ctx = getContext("2d")
    ctx.reset()
    const top = 3
    const bottom = height - 3
    ctx.strokeStyle = gridColor
    ctx.lineWidth = 1
    ctx.beginPath()
    for (let line = 0; line <= 3; ++line) {
      const y = top + line * (bottom - top) / 3
      ctx.moveTo(0, y)
      ctx.lineTo(width, y)
    }
    for (let line = 0; line <= 6; ++line) {
      const x = line * width / 6
      ctx.moveTo(x, top)
      ctx.lineTo(x, bottom)
    }
    ctx.stroke()
    if (samples.length < 2) return

    const newest = samples[samples.length - 1].time
    let maximum = 1
    for (const point of samples)
      maximum = Math.max(maximum, point.upload, point.download)

    trace("download", downloadColor)
    trace("upload", uploadColor)

    function trace(key, color) {
      ctx.beginPath()
      ctx.strokeStyle = color
      ctx.lineWidth = 2
      for (let i = 0; i < samples.length; ++i) {
        const point = samples[i]
        const x = width - (newest - point.time) * width / 60
        const y = bottom - point[key] / maximum * (bottom - top)
        if (i === 0) ctx.moveTo(x, y)
        else ctx.lineTo(x, y)
      }
      ctx.stroke()
    }
  }
}
