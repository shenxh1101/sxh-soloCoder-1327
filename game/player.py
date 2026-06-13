from game.constants import (
    PLAYER_SPEED, SCREEN_WIDTH, SCREEN_HEIGHT, HUD_HEIGHT
)


class Player:
    """玩家角色：位置、移动、朝向。"""

    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.radius = 14
        # 当前选中的工具/种子
        self.selected_tool = "hoe"        # hoe/water_can/sickle/axe
        self.selected_seed = None         # "wheat" 等作物ID
        self.mode = "tool"                # "tool" 或 "seed" 或 "fertilizer"
        # 朝向：left/right/up/down
        self.facing = "down"

    def update(self, dt, keys, bounds=None):
        """由键盘控制移动。"""
        if bounds is None:
            bounds = (0, HUD_HEIGHT, SCREEN_WIDTH, SCREEN_HEIGHT)
        minx, miny, maxx, maxy = bounds
        speed = PLAYER_SPEED
        dx = 0.0
        dy = 0.0
        # 方向键 / WASD
        if keys.get("left"):
            dx -= 1
        if keys.get("right"):
            dx += 1
        if keys.get("up"):
            dy -= 1
        if keys.get("down"):
            dy += 1
        if dx != 0 or dy != 0:
            length = (dx * dx + dy * dy) ** 0.5
            dx /= length
            dy /= length
            if abs(dx) > abs(dy):
                self.facing = "right" if dx > 0 else "left"
            else:
                self.facing = "down" if dy > 0 else "up"
            nx = self.x + dx * speed * dt
            ny = self.y + dy * speed * dt
            if minx + self.radius <= nx <= maxx - self.radius:
                self.x = nx
            if miny + self.radius <= ny <= maxy - self.radius:
                self.y = ny

    def front_point(self):
        """面朝方向的格子中心（用于操作）。"""
        d = 28
        f = self.facing
        if f == "left":
            return (self.x - d, self.y)
        if f == "right":
            return (self.x + d, self.y)
        if f == "up":
            return (self.x, self.y - d)
        return (self.x, self.y + d)

    def select_tool(self, tool_id):
        self.selected_tool = tool_id
        self.mode = "tool"
        self.selected_seed = None

    def select_seed(self, crop_id):
        self.selected_seed = crop_id
        self.mode = "seed"

    def select_fertilizer(self):
        self.mode = "fertilizer"
        self.selected_seed = None
