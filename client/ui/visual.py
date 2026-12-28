"""原创图形与过场。按时间绘制，不依赖视频文件或在线资源。"""
import os
import math
from pathlib import Path
from PyQt6.QtCore import Qt, QPointF, QRectF, QSize, QTimer, QElapsedTimer, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QPainter, QPainterPath, QPen, QFont, QFontMetrics, QColor, QPixmap, QIcon, QPolygonF
from PyQt6.QtWidgets import QWidget, QLabel, QPushButton
from PyQt6.QtSvg import QSvgRenderer
from client.ui.theme import SIGNAL, TEXT, MUTED

ART = str(Path(__file__).with_name("station.jpg"))
PATHS = {
    "首页": "M3 10L12 3 21 10V21H15V14H9V21H3Z",
    "我的收藏": "M12 21L3.8 13C-2 6 6 0 12 7C18 0 26 6 20.2 13Z",
    "我的发布": "M3 10V21H21V10M12 15V2M6 8L12 2 18 8",
    "我的消息": "M3 4H21V17H11L6 21V17H3ZM7 9H17M7 12H13",
    "交易历史": "M5 3H19V21H5ZM8 8H16M8 12H16M8 16H13",
    "个人中心": "M3 21C3 11 21 11 21 21M16 7A4 4 0 1 1 8 7A4 4 0 1 1 16 7",
    "设置": "M2 7H6M10 7H22M2 17H15M19 17H22M6 4H10V10H6ZM15 14H19V20H15Z",
    "AI 客服": "M3 14V11A9 9 0 0 1 21 11V17H17V11H21M3 11H7V17H3ZM19 17V21H12",
    "退出登录": "M11 3H3V21H11M9 12H22L17 7M22 12L17 17",
    "教材书籍": "M12 6Q8 3 2 5V19Q8 17 12 20Q16 17 22 19V5Q16 3 12 6V20",
    "数码电子": "M3 4H21V17H3ZM12 17V21M7 21H17M6 14H8",
    "生活用品": "M4 9H18V15Q18 20 13 20H9Q4 20 4 15ZM18 10H20Q24 13 18 15M8 3V6M13 3V6",
    "运动器材": "M2 9V15M5 6V18M8 8V16M8 12H16M16 8V16M19 6V18M22 9V15",
    "服饰鞋包": "M8 3Q12 9 16 3L22 7 19 12 17 11V21H7V11L5 12 2 7Z",
    "乐器文娱": "M9 17V6L21 3V15M9 10L21 7M9 17a3.5 3 0 1 1 -7 0a3.5 3 0 1 1 7 0M21 15a3.5 3 0 1 1 -7 0a3.5 3 0 1 1 7 0",
    "其他": "M3 7L12 2 21 7V17L12 22 3 17ZM3 7L12 12 21 7M12 12V22",
    "排序筛选": "M4 6H20M4 12H20M4 18H20",
    "search": "M17 10a7 7 0 1 1 -14 0a7 7 0 1 1 14 0M15 15L22 22",
    "刷新": "M20 5V10H15M20 10A8.5 8.5 0 1 0 20 15",
    "返回": "M15 4L7 12L15 20",
    "ai": "M10 3Q11 12 19 13Q11 14 10 22Q9 14 1 13Q9 12 10 3ZM19 2V8M16 5H22",
}


def symbol(key, size=20, color=TEXT, filled=False):
    path = PATHS.get(key, PATHS["其他"])
    data = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
            f'<path d="{path}" stroke="{color}" stroke-width="1.7" stroke-linejoin="round" '
            f'stroke-linecap="round" fill="{color if filled else "none"}"/></svg>')
    pic = QPixmap(2*size, 2*size)
    pic.fill(Qt.GlobalColor.transparent)
    with QPainter(pic) as p:
        QSvgRenderer(data.encode()).render(p)
    pic.setDevicePixelRatio(2)
    return pic


def button_icon(btn, name, size=18):
    icon = QIcon(symbol(name, size))
    if btn.isCheckable():
        heart = btn.property("role") == "heart"
        icon.addPixmap(symbol(name, size, TEXT if heart else "#FFFFFF", heart),
                       QIcon.Mode.Normal, QIcon.State.On)
    btn.setIcon(icon)
    btn.setIconSize(QSize(size, size))


def reduced():
    if os.getenv("CAMPUS_REDUCE_MOTION") == "1":
        return True
    if os.name == "nt":
        import ctypes
        enabled = ctypes.c_int(1)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
        return not enabled.value
    return False


ORBIT_GREY = "#B0B9B7"


class EmptyOrbit(QWidget):
    """空状态循环轨道：点阵、细线轨道、中央图标与两颗绕轨道循环移动的光点。"""

    symbol_key = "我的收藏"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(148)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.icon = symbol(self.symbol_key, 36, ORBIT_GREY)
        self.motion = QVariantAnimation(self)
        self.motion.setDuration(4600)
        self.motion.setStartValue(0.0)
        self.motion.setEndValue(1.0)
        self.motion.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.motion.setLoopCount(-1)  # 循环：光点一圈结束后继续
        self.motion.valueChanged.connect(self._refresh)

    def _refresh(self, _):
        self.update(self.width() // 2 - 132, 0, 264, self.height())

    def showEvent(self, event):
        super().showEvent(event)
        if reduced():
            self.motion.setCurrentTime(self.motion.duration())
        else:
            self.motion.start()

    def hideEvent(self, event):
        self.motion.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.translate(self.width() / 2, self.height() / 2)
            p.setPen(Qt.PenStyle.NoPen)
            for x in range(-14, 15):
                for y in range(-4, 5):
                    fade = 1 - (x / 15) ** 2 - (y / 5) ** 2
                    if fade > 0 and x*x + y*y > 3:
                        p.setBrush(QColor(76, 86, 91, round(68 * fade)))
                        p.drawEllipse(QPointF(18*x, 16*y), 0.9, 0.9)
            p.drawPixmap(-18, -18, self.icon)
            p.rotate(-12)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(ORBIT_GREY), 1))
            p.drawEllipse(QPointF(), 100, 34)
            p.setPen(QPen(QColor("#CFD5D2"), 1))
            p.drawArc(QRectF(-123, -46, 246, 92), 16*18, 16*93)
            p.drawArc(QRectF(-123, -46, 246, 92), 16*198, 16*93)
            angle = math.tau * self.motion.currentValue() - 0.47
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#52605F"))
            p.drawEllipse(QPointF(-100*math.cos(angle), -34*math.sin(angle)), 3, 3)
            p.setBrush(QColor(SIGNAL))
            p.setPen(QPen(QColor("#736619"), 0.9))
            p.drawEllipse(QPointF(100*math.cos(angle), 34*math.sin(angle)), 5, 5)


class FavoriteOrbit(EmptyOrbit):
    """我的收藏为空时的循环轨道（爱心图标）。"""
    symbol_key = "我的收藏"


class MyProductsOrbit(EmptyOrbit):
    """我的发布为空时的循环轨道（发布图标）。"""
    symbol_key = "我的发布"


class MessagesOrbit(EmptyOrbit):
    """我的消息为空时的循环轨道（消息图标）。"""
    symbol_key = "我的消息"


class TradesOrbit(EmptyOrbit):
    """交易历史为空时的循环轨道（交易记录图标）。"""
    symbol_key = "交易历史"


class SearchOrbit(EmptyOrbit):
    """首页没有可显示商品时的循环轨道（搜索图标）。"""
    symbol_key = "search"


def draw_mark(p, x, y, size, separation=0):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(x, y)
    p.scale(size/40, size/40)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(SIGNAL))
    for _ in range(2):
        p.drawPolygon(QPolygonF([QPointF(a-separation,b) for a,b in
                                [(-19,-2),(-10,-15),(19,-15),(13,-7),(-6,-7),(-10,-2)]]))
        p.rotate(180)
    p.restore()


def brand_mark():
    pic = QPixmap(80, 80)
    pic.fill(QColor(TEXT))
    with QPainter(pic) as p:
        draw_mark(p, 40, 40, 64)
    pic.setDevicePixelRatio(2)
    return pic


def label(p, x, y, text, size, color, spacing=0, bold=False, centered=False, right=False):
    font = QFont("Microsoft YaHei UI" if not text.isascii() else "Bahnschrift")
    font.setPixelSize(size)
    font.setBold(bold)
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    p.setFont(font)
    p.setPen(QColor(color))
    if centered:
        x -= p.fontMetrics().horizontalAdvance(text)/2
    elif right:
        x -= p.fontMetrics().horizontalAdvance(text)
    p.drawText(QPointF(x, y), text)


class CampusPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(510)
        self.image = QPixmap(ART)
        self.setAccessibleName("校园易物 · 校园二手交易平台")

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawPixmap(self.rect(), self.image)
            p.scale(self.width()/510, self.height()/640)
            p.fillRect(40, 36, 34, 34, QColor(TEXT))
            draw_mark(p,57,53,28)
            label(p,87,59,"CAMPUS TRADE",17,TEXT,2,True)
            p.fillRect(39,125,236,14,QColor(SIGNAL))
            label(p,37,134,"校园易物",55,TEXT,3,True)
            label(p,41,169,"校园二手交易平台",16,TEXT,3)
            from config import FIXED_SERVER_HOST, FIXED_SERVER_PORT
            server_text = f"{FIXED_SERVER_HOST}.{FIXED_SERVER_PORT}"
            # 服务器文字右对齐；斜杠单独用黄色、加粗并略加大
            rest_font = QFont("Bahnschrift")
            rest_font.setPixelSize(12)
            rest_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1)
            rest_width = QFontMetrics(rest_font).horizontalAdvance(server_text)
            label(p,470,622,server_text,12,"#C9D2CE",1,False,False,True)
            label(p,470-rest_width-7,622,"/",15,SIGNAL,1,True,False,True)


def ease(x):
    x = max(0., min(x, 1.))
    return x*x*(3-2*x)


class Arrival(QWidget):
    """启动覆层。可随时跳过，只在启动客户端时创建一次。"""
    duration = 2150

    def __init__(self, parent):
        super().__init__(parent)
        self.setGeometry(parent.rect())
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("校园易物启动动画，按任意键跳过")
        self.elapsed = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.t = 0

    def start(self):
        self.show()
        self.raise_()
        self.setFocus()
        self.elapsed.start()
        self.timer.start(16)

    def tick(self):
        self.t = self.elapsed.elapsed()/self.duration
        if self.t >= 1:
            self.finish()
        else:
            self.update()

    def finish(self):
        self.timer.stop()
        self.hide()
        self.parentWidget().login_user.setFocus()
        self.deleteLater()

    def keyPressEvent(self, event):
        self.finish()

    def mousePressEvent(self, event):
        self.finish()

    def event(self, event):
        if event.type() == event.Type.KeyPress and event.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            self.finish()
            return True
        return super().event(event)

    def paintEvent(self, event):
        t = self.t
        w, h = self.width(), self.height()
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            edge = (w+112)*ease((t-.73)/.27)
            clip = QPolygonF([QPointF(edge,0),QPointF(w+114,0),QPointF(w+114,h),QPointF(edge-112,h)])
            p.setClipRegion(clip_region(clip))
            p.fillRect(self.rect(), QColor("#15191B"))
            p.setPen(QPen(QColor("#22272A"),.8))
            for x in range(-10,11):
                p.drawLine(w//2+x*54,0,w//2+x*54,h)
                p.drawLine(0,h//2+x*54,w,h//2+x*54)
            label(p,36,43,"CAMPUS   /   TRADE",14,"#F7F9F6",2,True)
            label(p,36,h-31,"校园二手交易平台",14,"#C5CDCE",2)
            label(p,w-177,h-31,"点击或按键跳过",14,"#E1E6E7",1)
            p.save()
            p.translate(w/2,h/2)
            p.rotate(-10)
            converge = ease(t/.37)
            for i in range(2):
                p.setPen(QPen(QColor("#697275"),1))
                p.drawLine(-620,-80,-150,-80)
                p.setPen(QPen(QColor(SIGNAL),2))
                x = -580+430*converge
                p.drawLine(int(x)-91,-80,int(x),-80)
                p.setBrush(QColor(SIGNAL))
                p.drawEllipse(QPointF(x,-80),4,4)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.rotate(180)
            p.setPen(QPen(QColor("#546064"),.9))
            for j in range(3):
                p.drawArc(QRectF(-285-j*15,-98-j*5,570+j*30,196+j*10),int(16*(j*42+t*90)),int(16*320*ease(t/.45)))
            for i in [0,math.pi]:
                angle = i+math.pi*(.3+t*.94)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(SIGNAL))
                p.drawEllipse(QPointF(285*math.cos(angle),98*math.sin(angle)),4,4)
            p.restore()
            k = ease((t-.26)/.22)
            draw_mark(p,w/2,h/2-48*k,64,365*(1-ease(t/.32)))
            p.setOpacity(k)
            label(p,w/2,h/2+21+14*(1-k),"校园易物",42,"white",6,True,True)
            label(p,w/2,h/2+53,"CAMPUS TRADE",16,"#FFE329",5,True,True)
            p.setOpacity(1)
            if edge:
                p.setPen(QPen(QColor(SIGNAL),12))
                p.drawLine(QPointF(edge,0),QPointF(edge-112,h))


def clip_region(polygon):
    from PyQt6.QtGui import QRegion
    return QRegion(polygon.toPolygon())


class PageSignal(QWidget):
    """页首短线标示页面切换，不阻挡鼠标或焦点。"""
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setStyleSheet("background:" + SIGNAL)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(170)
        self.anim.setStartValue(0)
        self.anim.setEndValue(100)
        self.anim.valueChanged.connect(self.move_line)
        self.anim.finished.connect(self.hide)
        self.hide()

    def move_line(self, v):
        self.setGeometry(0, 0, round(self.parentWidget().width()*v/100), 3)

    def play(self):
        if not reduced():
            self.anim.stop()
            self.move_line(0)
            self.show()
            self.raise_()
            self.anim.start()

class ActionButton(QPushButton):
    """主动作统一使用右上切角，悬停时短线向右展开。"""
    def __init__(self, text):
        super().__init__(text)
        self.setProperty("role", "primary")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.line = QVariantAnimation(self)
        self.line.setStartValue(0)
        self.line.setEndValue(100)
        self.line.setDuration(110)
        self.line.valueChanged.connect(self.update_line)
        self.amount = 0

    def update_line(self, v):
        self.amount = v
        self.update()

    def enterEvent(self, event):
        super().enterEvent(event)
        if not reduced():
            self.line.setDirection(QVariantAnimation.Direction.Forward)
            self.line.start()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.line.setDirection(QVariantAnimation.Direction.Backward)
        if reduced():
            self.line.stop()
            self.update_line(0)
        else:
            self.line.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w, h = self.width(), self.height()
        self.setMask(clip_region(QPolygonF([QPointF(0,0), QPointF(w-9,0), QPointF(w,9),
                                          QPointF(w,h), QPointF(0,h)])))

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.amount and self.isEnabled() and not self.hasFocus():
            with QPainter(self) as p:
                p.fillRect(0,self.height()-2,self.width()*self.amount//100,2,QColor(TEXT))


class SectionTitle(QLabel):
    """页标题复用交换标记的一条斜边。"""
    def __init__(self, text):
        super().__init__(text)
        self.setContentsMargins(21,0,0,0)
        self.setObjectName("H1")

    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.translate(0,self.height()/2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(SIGNAL))
            p.drawPolygon(QPolygonF([QPointF(0,12),QPointF(7,-12),QPointF(15,-12),QPointF(8,12)]))


class DotField(QWidget):
    """极简点线背景：浅灰半透明的小点 + 细线缓慢漂移，透出下方纯色底。

    作为无边框透明子控件覆盖父容器，lower() 到最底层；不接收鼠标/焦点。
    开启减少动态效果（CAMPUS_REDUCE_MOTION 或 Windows 动画设置）时只画静态。
    """

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._phase = 0.0
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(55)
        self._timer.timeout.connect(self._tick)
        parent.installEventFilter(self)
        self.setGeometry(parent.rect())
        self.lower()

    def eventFilter(self, obj, event):
        if obj is self.parentWidget() and event.type() == event.Type.Resize:
            self.setGeometry(obj.rect())
            self.update()
        return False

    def showEvent(self, event):
        super().showEvent(event)
        if not reduced():
            self._clock.start()
            self._timer.start()

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def _tick(self):
        self._phase = self._clock.elapsed() / 1000.0
        self.update()

    @staticmethod
    def _fract(v):
        return v - math.floor(v)

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        if w < 80 or h < 80:
            return
        t = self._phase if not reduced() else 0.0
        cols = max(2, int(round(w / 168)))
        rows = max(2, int(round(h / 156)))
        pts = []
        for j in range(rows):
            for i in range(cols):
                idx = j * cols + i
                fx = self._fract(math.sin(idx * 12.9898 + 4.1414) * 43758.5453)
                fy = self._fract(math.sin(idx * 78.233 + 1.2345) * 24634.6345)
                x = (i + 0.18 + fx * 0.64) * w / cols
                y = (j + 0.18 + fy * 0.64) * h / rows
                x += math.sin(t * 0.20 + idx * 1.31) * 10.0
                y += math.cos(t * 0.16 + idx * 0.77) * 8.0
                pts.append((x, y))
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            line_pen = QPen(QColor(132, 140, 137, 34), 1.0)
            p.setPen(line_pen)
            reach = 176.0
            for a in range(len(pts)):
                ax, ay = pts[a]
                for b in range(a + 1, len(pts)):
                    bx, by = pts[b]
                    d = math.hypot(ax - bx, ay - by)
                    if d < reach:
                        p.setOpacity(1.0 - d / reach)
                        p.drawLine(QPointF(ax, ay), QPointF(bx, by))
            p.setOpacity(1.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(128, 137, 134, 72))
            for k, (x, y) in enumerate(pts):
                r = 2.4 if k % 5 == 0 else 1.7
                p.drawEllipse(QPointF(x, y), r, r)


APP_ICON_FILE = Path(__file__).with_name("app_icon.png")


def circular_app_icon(size: int) -> QPixmap:
    """程序 app_icon.png 的圆形裁切版本（悬浮按钮与小易头像共用）。"""
    src = QPixmap(str(APP_ICON_FILE))
    if src.isNull():
        return QPixmap()
    scaled = src.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                        Qt.TransformationMode.SmoothTransformation)
    x = max(0, (scaled.width() - size) // 2)
    y = max(0, (scaled.height() - size) // 2)
    out = QPixmap(size, size)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addEllipse(0, 0, size, size)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, scaled, x, y, size, size)
    painter.end()
    return out
