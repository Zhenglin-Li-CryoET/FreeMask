"""Capture only FreeMask gestures in the ChimeraX graphics window."""
from Qt.QtCore import QObject, QEvent, Qt


class BrushDrag(QObject):
    def __init__(self, tool):
        super().__init__()
        self.tool = tool
        self.last = None
        self.window = None

    def attach(self, window):
        self.last = None
        if self.window is not None:
            self.window.removeEventFilter(self)
        self.window = window
        if window is not None:
            window.installEventFilter(self)

    def eventFilter(self, obj, event):
        try:
            return self.handle(event)
        except Exception as error:
            self.last = None
            self.tool.status.setText(f"Brush error: {error}")
            self.tool.session.logger.report_exception()
            return False

    def handle(self, event):
        kind = event.type()
        types = QEvent.Type
        right = Qt.MouseButton.RightButton
        shift = Qt.KeyboardModifier.ShiftModifier
        tool = self.tool
        if kind in (types.FocusOut, types.Hide, types.UngrabMouse):
            self.last = None
        if kind in (types.MouseButtonPress, types.MouseButtonDblClick):
            if event.button() != right or event.modifiers() not in (
                    Qt.KeyboardModifier.NoModifier, shift) or not tool.ready():
                return False
            self.last = event.position() if hasattr(event, "position") else event.pos()
            self.action = tool.action.currentIndex()
            self.depth = bool(event.modifiers() & shift)
            if self.action:
                tool.snapshot()
                tool.move(tool.center, self.action)
            return True
        if self.last is None:
            return False
        release = kind == types.MouseButtonRelease and event.button() == right
        if not release and kind != types.MouseMove:
            return False
        if not release and not event.buttons() & right:
            self.last = None
            return False
        point = event.position() if hasattr(event, "position") else event.pos()
        delta = point - self.last
        self.last = None if release else point
        if not delta.isNull() and tool.ready():
            view = tool.session.main_view
            frame = tool.source.scene_position
            scale = view.pixel_size(frame * tool.center)
            dx, dy = scale * delta.x(), scale * delta.y()
            motion = (0, 0, dy) if self.depth else (dx, -dy, 0)
            scene = view.camera.position.transform_vector(motion)
            tool.move(tool.center + frame.inverse().transform_vector(scene), self.action)
        return True
