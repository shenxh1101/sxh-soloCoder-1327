import pygame
from game.constants import *
from game.crop import Crop
from game.farm import Tile


class Renderer:
    """负责绘制画面：背景、田地、作物、建筑、动物、玩家、NPC、HUD。"""

    def __init__(self, screen, fonts):
        self.screen = screen
        self.fonts = fonts
        # 简单缓存
        self._tile_cached_colors = {}

    # ========== 顶层绘制 ==========
    def draw_world(self, game):
        self.draw_background(game)
        self.draw_farm(game)
        self.draw_buildings(game)
        self.draw_animals_in_buildings(game)
        self.draw_npcs(game)
        self.draw_player(game)
        self.draw_weather_overlay(game)
        self.draw_daynight_overlay(game)
        self.draw_hud(game)
        self.draw_messages(game)
        if game.modal:
            self.draw_modal(game)

    # ---------- 背景 ----------
    def draw_background(self, game):
        season_col = SEASON_COLORS.get(game.time_mgr.season, COLOR_GRASS)
        # 整个地图区域
        rect = pygame.Rect(0, HUD_HEIGHT, SCREEN_WIDTH, SCREEN_HEIGHT - HUD_HEIGHT)
        self.screen.fill(season_col, rect)
        # 画草地纹理（简单的点）
        pygame.draw.rect(self.screen, (0, 0, 0, 12), rect, 2)

    # ---------- 田地 ----------
    def draw_farm(self, game):
        farm = game.farm
        for (gx, gy), tile in farm.tiles.items():
            if tile.occupant_building:
                continue
            rx, ry, rw, rh = farm.tile_rect(gx, gy)
            # 底色
            if tile.state == Tile.EMPTY:
                col = COLOR_GRASS
            elif tile.state == Tile.TILLED:
                # 干湿区分
                if tile.water_level > 0 or (tile.has_crop and tile.crop and tile.crop.water_received_today >= tile.crop.data["water_need"]):
                    col = COLOR_SOIL_WET
                else:
                    col = COLOR_SOIL_TILLED
            elif tile.state == Tile.ROCK:
                col = COLOR_STONE
            elif tile.state == Tile.WEED:
                col = (90, 150, 80)
            else:
                col = COLOR_GRASS
            pygame.draw.rect(self.screen, col, (rx, ry, rw, rh))
            # 格线
            pygame.draw.rect(self.screen, (50, 50, 50, 30), (rx, ry, rw, rh), 1)
            # 石块
            if tile.state == Tile.ROCK:
                pygame.draw.circle(self.screen, (90, 100, 110),
                                   (rx + rw // 2, ry + rh // 2), min(rw, rh) // 3)
                pygame.draw.circle(self.screen, (150, 160, 170),
                                   (rx + rw // 2 - 5, ry + rh // 2 - 5), min(rw, rh) // 6)
            # 杂草
            if tile.state == Tile.WEED:
                for i in range(3):
                    x = rx + 8 + i * 14
                    y = ry + rh - 8
                    pygame.draw.line(self.screen, (50, 120, 50),
                                     (x, y), (x - 3, y - 14), 2)
                    pygame.draw.line(self.screen, (50, 120, 50),
                                     (x, y), (x + 3, y - 12), 2)
            # 作物
            if tile.has_crop:
                self._draw_crop(tile.crop, rx, ry, rw, rh)

        # 高亮玩家面前的格子
        fx, fy = game.player.front_point()
        gpos = farm.point_to_grid(fx, fy)
        if gpos:
            t = farm.get_tile(*gpos)
            if t and not t.occupant_building:
                rx, ry, rw, rh = farm.tile_rect(*gpos)
                s = pygame.Surface((rw, rh), pygame.SRCALPHA)
                s.fill((255, 255, 120, 60))
                self.screen.blit(s, (rx, ry))
                pygame.draw.rect(self.screen, (255, 220, 60), (rx, ry, rw, rh), 2)

    def _draw_crop(self, crop: Crop, rx, ry, rw, rh):
        data = crop.data
        stages = data["stages"]
        # 选取颜色
        if crop.is_withered:
            col = (120, 100, 60)
        elif crop.is_burnt:
            col = (50, 40, 30)
        elif crop.stage == 0:
            col = data["color_seed"]
        elif crop.stage == 1:
            col = data["color_sprout"]
        elif crop.stage < stages - 1:
            col = data["color_grow"]
        else:
            col = data["color_mature"]
        # 根据阶段画不同图案
        cx, cy = rx + rw // 2, ry + rh // 2
        if crop.is_withered or crop.is_burnt:
            # 枯枝
            pygame.draw.line(self.screen, col, (cx - 8, cy + 10), (cx + 8, cy - 10), 2)
            pygame.draw.line(self.screen, col, (cx + 8, cy + 10), (cx - 8, cy - 10), 2)
            return
        if crop.stage == 0:
            # 种子：小土堆
            pygame.draw.ellipse(self.screen, col, (cx - 8, cy + 4, 16, 8))
        elif crop.stage == 1:
            # 小芽
            pygame.draw.line(self.screen, col, (cx, cy + 8), (cx, cy - 4), 2)
            pygame.draw.circle(self.screen, col, (cx, cy - 6), 4)
        elif crop.stage < stages - 1:
            # 成长株
            for dx in (-5, 0, 5):
                pygame.draw.line(self.screen, col, (cx + dx, cy + 10), (cx + dx, cy - 12), 3)
                pygame.draw.circle(self.screen, col, (cx + dx, cy - 14), 5)
        else:
            # 成熟
            if crop.crop_id in ("pumpkin", "tomato", "strawberry", "blueberry", "corn"):
                # 果实
                pygame.draw.circle(self.screen, col, (cx, cy - 2), 10)
                pygame.draw.circle(self.screen, (70, 140, 70), (cx + 2, cy - 12), 4)
            else:
                # 麦穗/稻穗/白菜等
                pygame.draw.rect(self.screen, col, (cx - 10, cy - 12, 20, 22), border_radius=4)
                pygame.draw.line(self.screen, (70, 140, 70), (cx, cy + 10), (cx, cy - 14), 2)
        # 烧苗警告
        if crop.fertilized_today >= 2 and not crop.is_burnt:
            pygame.draw.circle(self.screen, (255, 80, 0), (rx + rw - 8, ry + 8), 4)
        # 缺水提醒
        if crop.water_received_today < max(1, data["water_need"]) and not crop.is_mature:
            pygame.draw.circle(self.screen, (60, 130, 200), (rx + 8, ry + 8), 3)

    # ---------- 建筑 ----------
    def draw_buildings(self, game):
        for b in game.animal_farm.buildings:
            data = b.data
            w, h = b.size
            rx = FARM_START_X + b.origin_gx * FARM_TILE
            ry = FARM_START_Y + b.origin_gy * FARM_TILE
            rw = w * FARM_TILE
            rh = h * FARM_TILE
            # 墙体
            pygame.draw.rect(self.screen, data["color"], (rx, ry, rw, rh))
            # 屋顶
            pygame.draw.polygon(self.screen, data["roof_color"], [
                (rx - 4, ry),
                (rx + rw + 4, ry),
                (rx + rw, ry + 14),
                (rx, ry + 14),
            ])
            # 边框
            pygame.draw.rect(self.screen, (60, 40, 30), (rx, ry, rw, rh), 2)
            # 门
            if b.building_id == "fish_pond":
                pygame.draw.ellipse(self.screen, (30, 90, 160), (rx + 8, ry + rh // 2 - 4, rw - 16, 16))
            else:
                pygame.draw.rect(self.screen, (80, 50, 30),
                                 (rx + rw // 2 - 10, ry + rh - 26, 20, 22))
            # 标签
            cap_surf = self.fonts["small"].render(
                f"{b.name_cn} {len(b.animals)}/{data['max_animals']}",
                True, COLOR_TEXT_LIGHT
            )
            self.screen.blit(cap_surf, (rx + 4, ry - 16))

    def draw_animals_in_buildings(self, game):
        for b in game.animal_farm.buildings:
            data = b.data
            w, h = b.size
            rx = FARM_START_X + b.origin_gx * FARM_TILE
            ry = FARM_START_Y + b.origin_gy * FARM_TILE
            rw = w * FARM_TILE
            rh = h * FARM_TILE
            # 动物画在建筑里
            animal_data = ANIMALS[b.animal_kind_id]
            col = animal_data["color"]
            cols = min(3, max(1, len(b.animals)))
            for i, a in enumerate(b.animals):
                offset_x = 10 + (i % cols) * (rw - 20) // max(1, cols)
                offset_y = 30 + (i // cols) * 24
                if offset_y + 12 >= rh - 6:
                    continue
                cx = rx + offset_x + 6
                cy = ry + offset_y + 6
                if b.animal_kind_id == "fish":
                    pygame.draw.ellipse(self.screen, col, (cx - 8, cy - 4, 16, 10))
                    pygame.draw.polygon(self.screen, col, [
                        (cx + 8, cy), (cx + 14, cy - 5), (cx + 14, cy + 5)
                    ])
                else:
                    pygame.draw.circle(self.screen, col, (cx, cy), 8)
                    # 头
                    hx = cx + (6 if b.animal_kind_id == "cow" else 4)
                    pygame.draw.circle(self.screen, col, (hx, cy - 4), 5)
                    if a.is_sick:
                        pygame.draw.circle(self.screen, COLOR_WARNING, (cx, cy - 12), 3)

    # ---------- NPCs ----------
    def draw_npcs(self, game):
        for npc in game.npc_mgr.npcs:
            # 影子
            pygame.draw.ellipse(self.screen, (0, 0, 0, 40),
                                (npc.x - 10, npc.y + 10, 20, 6))
            # 身体
            pygame.draw.rect(self.screen, npc.color,
                             (npc.x - 8, npc.y - 6, 16, 20), border_radius=3)
            # 头
            pygame.draw.circle(self.screen, (245, 220, 180),
                               (int(npc.x), int(npc.y - 14)), 8)
            # 眼睛
            pygame.draw.circle(self.screen, (40, 40, 40),
                               (int(npc.x - 2), int(npc.y - 14)), 1)
            pygame.draw.circle(self.screen, (40, 40, 40),
                               (int(npc.x + 2), int(npc.y - 14)), 1)
            # 名字
            name_surf = self.fonts["small"].render(npc.name, True, COLOR_TEXT)
            self.screen.blit(name_surf, (npc.x - name_surf.get_width() // 2, npc.y - 30))
            # 任务标记
            if npc.available_quest and not npc.available_quest.completed:
                if npc.available_quest.accepted:
                    c = (80, 180, 255)
                else:
                    c = (255, 220, 60)
                pygame.draw.circle(self.screen, c,
                                   (int(npc.x + 10), int(npc.y - 24)), 5)
                pygame.draw.circle(self.screen, (40, 40, 40),
                                   (int(npc.x + 10), int(npc.y - 24)), 5, 1)

    # ---------- 玩家 ----------
    def draw_player(self, game):
        p = game.player
        # 影子
        pygame.draw.ellipse(self.screen, (0, 0, 0, 60),
                            (p.x - 12, p.y + 12, 24, 8))
        # 身体
        pygame.draw.rect(self.screen, (52, 152, 219),
                         (p.x - 10, p.y - 8, 20, 22), border_radius=3)
        # 头
        pygame.draw.circle(self.screen, (245, 220, 180),
                           (int(p.x), int(p.y - 16)), 10)
        # 帽子
        pygame.draw.rect(self.screen, (180, 100, 60),
                         (p.x - 12, p.y - 26, 24, 4))
        pygame.draw.rect(self.screen, (180, 100, 60),
                         (p.x - 7, p.y - 32, 14, 6), border_radius=2)
        # 朝向指示（简单的手/工具位置）
        fx, fy = p.front_point()
        if p.mode == "tool":
            tool_colors = {
                "hoe": (180, 130, 70),
                "water_can": (41, 128, 185),
                "sickle": (180, 180, 190),
                "axe": (150, 90, 60),
            }
            col = tool_colors.get(p.selected_tool, (200, 200, 200))
            pygame.draw.line(self.screen, (120, 80, 40),
                             (p.x, p.y), (fx, fy), 3)
            pygame.draw.circle(self.screen, col, (int(fx), int(fy)), 5)
        elif p.mode == "seed" and p.selected_seed:
            data = CROPS.get(p.selected_seed, {})
            col = data.get("color_seed", (180, 180, 120))
            pygame.draw.circle(self.screen, col, (int(fx), int(fy)), 4)
        elif p.mode == "fertilizer":
            pygame.draw.circle(self.screen, (160, 130, 70), (int(fx), int(fy)), 4)

    # ---------- 天气/夜晚覆盖层 ----------
    def draw_weather_overlay(self, game):
        wm = game.weather_mgr
        if wm.is_raining():
            # 雨线
            for i in range(80):
                x = (i * 73 + pygame.time.get_ticks() // 4) % SCREEN_WIDTH
                y = (i * 47 + pygame.time.get_ticks() // 2) % (SCREEN_HEIGHT - HUD_HEIGHT) + HUD_HEIGHT
                pygame.draw.line(self.screen, (160, 190, 230, 150),
                                 (x, y), (x - 3, y + 10), 1)
        elif wm.is_frost():
            # 霜冻：边框霜
            s = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            pygame.draw.rect(s, (200, 220, 255, 60),
                             (0, HUD_HEIGHT, SCREEN_WIDTH, SCREEN_HEIGHT - HUD_HEIGHT), 20)
            self.screen.blit(s, (0, 0))
        elif wm.is_drought():
            s = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            s.fill((255, 180, 80, 30))
            self.screen.blit(s, (0, HUD_HEIGHT))

    def draw_daynight_overlay(self, game):
        ratio = game.time_mgr.daylight_ratio
        if ratio >= 1.0:
            return
        # 暗度 = 1 - ratio
        darkness = int(120 * (1.0 - ratio))
        s = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        s.fill((10, 10, 40, darkness))
        self.screen.blit(s, (0, HUD_HEIGHT))

    # ========== HUD ==========
    def draw_hud(self, game):
        # 顶部栏
        bar_rect = pygame.Rect(0, 0, SCREEN_WIDTH, HUD_HEIGHT)
        pygame.draw.rect(self.screen, COLOR_UI_BG, bar_rect)
        pygame.draw.line(self.screen, COLOR_UI_BORDER,
                         (0, HUD_HEIGHT - 1), (SCREEN_WIDTH, HUD_HEIGHT - 1), 2)
        # 日期
        date_txt = f"{game.time_mgr.format_date()}  {game.time_mgr.format_time()}"
        ds = self.fonts["med"].render(date_txt, True, COLOR_TEXT)
        self.screen.blit(ds, (12, 8))
        # 天气
        wtxt = f"天气：{game.weather_mgr.name_cn}"
        ws = self.fonts["small"].render(wtxt, True, COLOR_TEXT)
        self.screen.blit(ws, (12, 34))
        # 季节图标
        sc = SEASON_COLORS.get(game.time_mgr.season, (255, 255, 255))
        pygame.draw.rect(self.screen, sc, (ds.get_width() + 24, 8, 24, 20), border_radius=3)
        pygame.draw.rect(self.screen, COLOR_UI_BORDER, (ds.get_width() + 24, 8, 24, 20), 1)
        # 金币
        pygame.draw.circle(self.screen, COLOR_GOLD, (SCREEN_WIDTH - 240, 18), 8)
        gold_s = self.fonts["med"].render(f"{game.gold}", True, COLOR_TEXT)
        self.screen.blit(gold_s, (SCREEN_WIDTH - 226, 8))
        # 水量（水壶）
        can = game.tools.get("water_can")
        wl = game.tools.water_amount
        water_s = self.fonts["small"].render(
            f"水壶 {wl}/{can['capacity']}", True, COLOR_TEXT
        )
        self.screen.blit(water_s, (SCREEN_WIDTH - 226, 34))
        # 工具条
        tools_order = ["hoe", "water_can", "sickle", "axe"]
        labels = ["1 锄", "2 壶", "3 镰", "4 斧"]
        start_x = 12
        y = HUD_HEIGHT - 44
        for i, (tid, label) in enumerate(zip(tools_order, labels)):
            bx = start_x + i * 84
            selected = (game.player.mode == "tool" and game.player.selected_tool == tid)
            col = (255, 240, 200) if selected else COLOR_BUTTON
            pygame.draw.rect(self.screen, col, (bx, y, 78, 36), border_radius=6)
            pygame.draw.rect(self.screen, COLOR_UI_BORDER, (bx, y, 78, 36), 2 if selected else 1)
            lv = game.tools.levels.get(tid, 1)
            txt = f"{label} Lv{lv}"
            s = self.fonts["small"].render(txt, True, COLOR_TEXT)
            self.screen.blit(s, (bx + 6, y + 10))
        # 模式提示
        mode_txt = ""
        if game.player.mode == "tool":
            mode_txt = f"当前：{game.tools.tool_cn_name(game.player.selected_tool)}"
        elif game.player.mode == "seed" and game.player.selected_seed:
            cname = CROPS[game.player.selected_seed]["cn_name"]
            have = game.inventory.get(f"{game.player.selected_seed}_seed", 0)
            mode_txt = f"播种：{cname}种子 (剩{have})"
        elif game.player.mode == "fertilizer":
            have = game.inventory.get("fertilizer", 0)
            mode_txt = f"施肥模式 (剩{have})"
        if mode_txt:
            ms = self.fonts["small"].render(mode_txt, True, COLOR_TEXT)
            self.screen.blit(ms, (SCREEN_WIDTH - 420, HUD_HEIGHT - 36))
        # 肥料/饲料存量
        fert = game.inventory.get("fertilizer", 0)
        feed = game.inventory.get("animal_feed", 0)
        sts = self.fonts["small"].render(f"肥料:{fert}  饲料:{feed}", True, COLOR_TEXT)
        self.screen.blit(sts, (SCREEN_WIDTH - 420, HUD_HEIGHT - 60))

    def draw_messages(self, game):
        if not game.messages:
            return
        msgs = game.messages[-5:]
        y = SCREEN_HEIGHT - 20 - len(msgs) * 18
        for line in msgs:
            surf = self.fonts["small"].render(line, True, COLOR_TEXT_LIGHT)
            bg = pygame.Surface((surf.get_width() + 12, surf.get_height() + 4), pygame.SRCALPHA)
            bg.fill((0, 0, 0, 140))
            self.screen.blit(bg, (12, y - 2))
            self.screen.blit(surf, (18, y))
            y += 18

    # ========== Modal 菜单 ==========
    def draw_modal(self, game):
        s = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        s.fill((0, 0, 0, 140))
        self.screen.blit(s, (0, 0))
        # 菜单区域
        mw, mh = 780, 480
        mx = (SCREEN_WIDTH - mw) // 2
        my = (SCREEN_HEIGHT - mh) // 2
        pygame.draw.rect(self.screen, COLOR_UI_BG, (mx, my, mw, mh), border_radius=10)
        pygame.draw.rect(self.screen, COLOR_UI_BORDER, (mx, my, mw, mh), 3, border_radius=10)
        # 标题
        title = game.modal.get("title", "菜单")
        ts = self.fonts["big"].render(title, True, COLOR_TEXT)
        self.screen.blit(ts, (mx + 20, my + 12))
        # 内容
        game.modal_render(game, mx, my, mw, mh, self)
        # 底部提示
        close = self.fonts["small"].render("[按 ESC 或点击右上角 X 关闭]", True, COLOR_TEXT)
        self.screen.blit(close, (mx + mw - close.get_width() - 14, my + mh - 22))

    # 辅助：画按钮
    def draw_button(self, rect, text, color=None, selected=False):
        col = color or COLOR_BUTTON
        if selected:
            col = COLOR_BUTTON_HOVER
        pygame.draw.rect(self.screen, col, rect, border_radius=6)
        pygame.draw.rect(self.screen, COLOR_UI_BORDER, rect, 2, border_radius=6)
        ts = self.fonts["small"].render(text, True, COLOR_TEXT)
        self.screen.blit(ts, (
            rect.x + (rect.width - ts.get_width()) // 2,
            rect.y + (rect.height - ts.get_height()) // 2,
        ))
