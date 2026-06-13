"""
像素风农场经营游戏主程序
操作说明：
  移动：WASD / 方向键
  切换工具：1 锄头  2 水壶  3 镰刀  4 斧头
  空格 / 左键：执行当前工具/播种/施肥（在面前格）
  R：给泉水壶
  F：切换到施肥模式
  5~9 / 0：快速选种子（按库存按季节显示)
  Q：和最近的 NPC 交互（接/交任务）
  M：市场
  T：铁匠铺升级
  B：建造菜单（建鸡舍/牛棚/鱼塘，扩展土地）
  A：动物管理（喂食/清洁/收集/买动物）
  S：手动保存  L：读取存档
  + / -：时间流速
  ESC：关闭菜单 / 退出确认
"""

import sys
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "")  # 兼容某些环境
import pygame

from game.constants import *
from game.time_manager import TimeManager
from game.weather import WeatherManager
from game.farm import Farm, Tile
from game.animal import AnimalFarmManager, Building
from game.market import Market, _item_cn_name
from game.tools import ToolManager
from game.npc import NPCManager
from game.player import Player
from game.renderer import Renderer
from game.save_manager import SaveManager


# ============================================================
#  游戏总控对象
# ============================================================
class Game:
    def __init__(self):
        pygame.init()
        try:
            pygame.mixer.init()
        except Exception:
            pass
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("像素农场主 - Pixel Farm")
        self.clock = pygame.time.Clock()
        self._init_fonts()
        self.renderer = Renderer(self.screen, self.fonts)
        self.save_mgr = SaveManager()
        self.time_speed = 1.0  # 时间流速倍率
        self._build_new_game()
        # 当前菜单/弹窗：None 表示无弹窗
        self.modal = None
        self.modal_render = self._render_noop
        self.modal_click = None
        self.modal_key = None
        self._build_buttons_registry = None  # 建造菜单选中的建筑ID
        self._market_tab = "sell"            # market 子 tab
        self._smithy_selected = None
        self.running = True
        self.fps_text = ""

    # ---------- 字体 ----------
    def _init_fonts(self):
        pygame.font.init()
        size_map = {"small": 16, "med": 20, "big": 28, "title": 40}
        self.fonts = {}
        # 尝试多个常见中文字体
        candidates = [
            "microsoftyahei", "microsoftyaheiui", "simhei", "simsun",
            "msyh", "dengxian", "kaiti", "fangsong",
            "notosanscjksc", "notosanscjk", "pingfangsc",
            "arialunicodems", "meiryo", "malgungothic",
        ]
        base_font = None
        for name in candidates:
            try:
                path = pygame.font.match_font(name)
                if path:
                    base_font = path
                    break
            except Exception:
                continue
        for k, size in size_map.items():
            try:
                self.fonts[k] = pygame.font.Font(base_font, size) if base_font else pygame.font.SysFont(None, size)
            except Exception:
                self.fonts[k] = pygame.font.SysFont(None, size)

    # ---------- 新游戏 ----------
    def _build_new_game(self):
        self.time_mgr = TimeManager()
        self.weather_mgr = WeatherManager(self.time_mgr)
        self.farm = Farm(self.time_mgr, self.weather_mgr)
        self.animal_farm = AnimalFarmManager(self.time_mgr, self.farm)
        self.market = Market(self.time_mgr)
        self.tools = ToolManager(START_TOOLS_LEVEL)
        self.npc_mgr = NPCManager(self.time_mgr, count=4)
        self.gold = START_GOLD
        self.inventory = dict(START_INVENTORY)
        self.player = Player(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 120)
        self.messages = ["欢迎来到像素农场！按 H 查看帮助。"]
        # 事件回调：跨日信息
        self.time_mgr.on_day_passed(self._on_day_passed_log)
        self.time_mgr.on_season_passed(self._on_season_passed_log)
        self._market_initial_roll()

    def _market_initial_roll(self):
        pass  # Market 自己会 roll

    def _on_day_passed_log(self, tm):
        self.msg(f"—— {tm.format_date()} 开始，天气：{self.weather_mgr.name_cn} ——")
        # 自动尝试收集动物产出
        products = self.animal_farm.collect_all_products()
        if products:
            for pid, qty in products:
                self.inventory[pid] = self.inventory.get(pid, 0) + qty
            summary = "、".join([f"{_item_cn_name(p)}x{q}" for p, q in products])
            self.msg(f"动物们产出了：{summary}（已自动收入背包）")

    def _on_season_passed_log(self, tm):
        self.msg(f"☘ 进入 {tm.season_name_cn} 季！注意作物季节限制。")
        avails = get_available_crops(tm.season)
        self.msg(f"  本季可种植：" + "、".join([CROPS[c]["cn_name"] for c in avails]))

    def msg(self, text):
        if not text:
            return
        self.messages.append(text)
        if len(self.messages) > 80:
            self.messages = self.messages[-80:]

    # ---------- 工具/操作 ----------
    def _front_tile(self):
        fx, fy = self.player.front_point()
        gp = self.farm.point_to_grid(fx, fy)
        if not gp:
            return None, None
        return gp, self.farm.get_tile(*gp)

    def use_current_on_front(self):
        """在玩家面前的格子执行当前操作。"""
        gp, tile = self._front_tile()
        if not gp or not tile:
            return
        gx, gy = gp
        # 根据模式分派
        if self.player.mode == "tool":
            tool = self.player.selected_tool
            if tool == "hoe":
                if tile.state == Tile.ROCK:
                    self.msg("这里有石块，先用斧头清理（按 4 切到斧头）。")
                    return
                if tile.state in (Tile.EMPTY, Tile.WEED):
                    # 锄头的 range 可以一次锄多格
                    lv = self.tools.get("hoe")
                    r = lv.get("range", 1)
                    # 沿朝向方向的一排
                    dx, dy = 0, 0
                    if self.player.facing == "left":
                        dx = -1
                    elif self.player.facing == "right":
                        dx = 1
                    elif self.player.facing == "up":
                        dy = -1
                    else:
                        dy = 1
                    for i in range(r):
                        tx, ty = gx + dx * i, gy + dy * i
                        t = self.farm.get_tile(tx, ty)
                        if t and t.state in (Tile.EMPTY, Tile.WEED) and not t.occupant_building:
                            t.state = Tile.TILLED
                    self.msg(f"锄头开垦了 {r} 格土地。")
                elif tile.has_crop and tile.crop.is_dead:
                    # 锄头可以铲除死作物
                    tile.remove_crop()
                    self.msg("铲除了一株枯萎/烧苗作物。")
            elif tool == "water_can":
                lv = self.tools.get("water_can")
                water_per = lv["water_per_use"]
                r = lv["range"]
                # 范围内浇灌
                dx, dy = 0, 0
                if self.player.facing == "left":
                    dx = -1
                elif self.player.facing == "right":
                    dx = 1
                elif self.player.facing == "up":
                    dy = -1
                else:
                    dy = 1
                watered = 0
                for i in range(r):
                    tx, ty = gx + dx * i, gy + dy * i
                    t = self.farm.get_tile(tx, ty)
                    if t and not t.occupant_building and self.tools.water_amount >= water_per:
                        used = self.tools.consume_water(water_per)
                        if used > 0:
                            self.farm.water_tile(tx, ty, used)
                            watered += 1
                if watered > 0:
                    self.msg(f"浇水完成，共浇灌 {watered} 格。(水壶 {self.tools.water_amount}/{lv['capacity']})")
                elif self.tools.water_amount <= 0:
                    self.msg("水壶空了！按 R 去泉水旁接水。")
                else:
                    self.msg("没什么好浇的。")
            elif tool == "sickle":
                lv = self.tools.get("sickle")
                r = lv["range"]
                bonus = lv.get("bonus", 0.0)
                dx, dy = 0, 0
                if self.player.facing == "left":
                    dx = -1
                elif self.player.facing == "right":
                    dx = 1
                elif self.player.facing == "up":
                    dy = -1
                else:
                    dy = 1
                total_items = []
                for i in range(r):
                    tx, ty = gx + dx * i, gy + dy * i
                    items = self.farm.harvest_tile(tx, ty, sell_bonus=bonus)
                    total_items.extend(items)
                if total_items:
                    for cid, qty in total_items:
                        self.inventory[cid] = self.inventory.get(cid, 0) + qty
                    summary = "、".join([f"{_item_cn_name(c)}x{q}" for c, q in total_items])
                    self.msg(f"收割：{summary}，已入背包。(镰刀加成 {int(bonus*100)}%)")
                else:
                    # 镰刀也能清理杂草
                    if tile.state == Tile.WEED:
                        tile.state = Tile.EMPTY
                        self.msg("镰刀清除了杂草。")
                    elif tile.has_crop and tile.crop.is_dead:
                        tile.remove_crop()
                        self.msg("镰刀清理了死作物。")
                    else:
                        self.msg("这里没有成熟的作物。")
            elif tool == "axe":
                cleared = 0
                r = self.tools.get("axe").get("power", 1)
                dx, dy = 0, 0
                if self.player.facing == "left":
                    dx = -1
                elif self.player.facing == "right":
                    dx = 1
                elif self.player.facing == "up":
                    dy = -1
                else:
                    dy = 1
                for i in range(max(1, r)):
                    tx, ty = gx + dx * i, gy + dy * i
                    if self.farm.clear_rock_weed(tx, ty):
                        cleared += 1
                if cleared > 0:
                    self.msg(f"斧头清理了 {cleared} 处障碍。")
                else:
                    self.msg("没有需要清理的石块/杂草/死作物。")
        elif self.player.mode == "seed":
            cid = self.player.selected_seed
            if not cid:
                return
            seed_key = f"{cid}_seed"
            if self.inventory.get(seed_key, 0) <= 0:
                self.msg(f"没有 {_item_cn_name(seed_key)} 了，去商店购买。")
                self.player.mode = "tool"
                return
            ok = self.farm.plant_seed(gx, gy, cid)
            if ok:
                self.inventory[seed_key] -= 1
                if self.inventory[seed_key] <= 0:
                    del self.inventory[seed_key]
                self.msg(f"种下了 {CROPS[cid]['cn_name']}。")
            else:
                # 给出详细原因
                if not tile.is_tilled:
                    self.msg("这格还没开垦，先用锄头锄地。")
                elif tile.has_crop:
                    self.msg("这格已经种着作物了。")
                else:
                    self.msg(f"{CROPS[cid]['cn_name']} 不能在{self.time_mgr.season_name_cn}季种植。")
        elif self.player.mode == "fertilizer":
            if self.inventory.get("fertilizer", 0) <= 0:
                self.msg("没有肥料了，去商店购买。")
                self.player.mode = "tool"
                return
            ok, burnt = self.farm.fertilize_tile(gx, gy)
            if ok:
                self.inventory["fertilizer"] -= 1
                if self.inventory["fertilizer"] <= 0:
                    del self.inventory["fertilizer"]
                if burnt:
                    self.msg("施肥过多，作物烧苗了！注意连续施肥次数。")
                else:
                    self.msg("施肥成功，作物生长加速。")

    # ============================================================
    #  Modal 菜单
    # ============================================================
    def open_modal(self, title, render_fn, click_fn=None, key_fn=None):
        self.modal = {"title": title}
        self.modal_render = render_fn
        self.modal_click = click_fn or (lambda g, mx, my, btn: False)
        self.modal_key = key_fn or (lambda g, ev: False)

    def close_modal(self):
        self.modal = None
        self.modal_render = self._render_noop
        self.modal_click = None
        self.modal_key = None

    def _render_noop(self, g, mx, my, mw, mh, r):
        pass

    # ----------------- 帮助菜单 -----------------
    def open_help(self):
        def render(g, mx, my, mw, mh, r):
            lines = [
                "操作说明：",
                "  WASD / 方向键：移动",
                "  空格 / 鼠标左键：在面前格执行操作",
                "  1/2/3/4：切换 锄/水壶/镰刀/斧头",
                "  R：泉水壶    F：切换到施肥模式",
                "  5~8：快速选择当季种子（按拥有顺序）",
                "  Q：和最近的村民对话（接/交任务）",
                "  M：市场（卖出/买入）    T：铁匠铺（升级工具）",
                "  B：建造/扩建     A：动物管理（喂食/清洁/购买）",
                "  S：手动保存     L：读取存档",
                "  + / -：调节时间速度   ESC：关闭菜单/退出确认",
            ]
            yy = my + 60
            for ln in lines:
                s = self.fonts["small"].render(ln, True, COLOR_TEXT)
                self.screen.blit(s, (mx + 30, yy))
                yy += 26
        self.open_modal("操作帮助", render)

    # ----------------- 市场菜单 -----------------
    def _open_market(self):
        self._market_tab = "sell"

        def render(g, mx, my, mw, mh, r):
            # tab 按钮
            sell_rect = pygame.Rect(mx + 20, my + 55, 120, 34)
            buy_rect = pygame.Rect(mx + 150, my + 55, 120, 34)
            r.draw_button(sell_rect, "卖出", selected=(self._market_tab == "sell"))
            r.draw_button(buy_rect, "买入（种子/肥料/饲料）",
                          selected=(self._market_tab == "buy"))
            # 保存 rect 给点击
            self._market_sell_rect = sell_rect
            self._market_buy_rect = buy_rect
            # 内容
            cx = mx + 20
            cy = my + 105
            area_h = mh - 150
            if self._market_tab == "sell":
                self._draw_market_sell(cx, cy, mw - 40, area_h)
            else:
                self._draw_market_buy(cx, cy, mw - 40, area_h)

        def click(g, mpx, mpy, btn):
            if self._market_sell_rect.collidepoint(mpx, mpy):
                self._market_tab = "sell"
                return True
            if self._market_buy_rect.collidepoint(mpx, mpy):
                self._market_tab = "buy"
                return True
            if self._market_tab == "sell":
                return self._market_sell_click(mpx, mpy)
            else:
                return self._market_buy_click(mpx, mpy)
            return False

        self.open_modal("市场交易", render, click)

    def _draw_market_sell(self, x, y, w, h):
        # 列标题
        headers = ["物品", "库存", "今日价格", "操作"]
        col_w = [w * 0.30, w * 0.15, w * 0.25, w * 0.30]
        xx = x
        for hd, cw in zip(headers, col_w):
            s = self.fonts["small"].render(hd, True, COLOR_TEXT)
            pygame.draw.rect(self.screen, COLOR_BUTTON_HOVER, (xx, y, cw, 24))
            self.screen.blit(s, (xx + 4, y + 4))
            xx += cw
        yy = y + 28
        self._market_sell_buttons = []
        # 只列出可卖的
        sellable = [k for k in self.inventory if k in self.market.all_items]
        if not sellable:
            s = self.fonts["small"].render("（暂无可卖物品：作物/动物产品）", True, COLOR_TEXT)
            self.screen.blit(s, (x + 8, yy + 8))
            return
        for item in sellable:
            qty = self.inventory[item]
            name = self.market.cn_name(item)
            price = self.market.sell_price_label(item)
            # 画行
            row = [name, f"{qty}", price]
            xx = x
            for t, cw in zip(row, col_w[:3]):
                s = self.fonts["small"].render(t, True, COLOR_TEXT)
                pygame.draw.rect(self.screen, (250, 246, 230), (xx, yy, cw, 26))
                self.screen.blit(s, (xx + 4, yy + 5))
                xx += cw
            # 按钮：1/全部
            b1 = pygame.Rect(xx, yy, 60, 26)
            self.renderer.draw_button(b1, "卖1")
            bAll = pygame.Rect(xx + 64, yy, 80, 26)
            self.renderer.draw_button(bAll, f"卖全部")
            self._market_sell_buttons.append((b1, item, 1))
            self._market_sell_buttons.append((bAll, item, qty))
            yy += 30

    def _market_sell_click(self, mpx, mpy):
        for rect, item, qty in getattr(self, "_market_sell_buttons", []):
            if rect.collidepoint(mpx, mpy):
                bonus = self.tools.get("sickle").get("bonus", 0.0) if item in CROPS else 0.0
                price, ok, desc = self.market.sell_from_inventory(self.inventory, item, qty, extra_bonus=bonus)
                if ok:
                    self.gold += price
                self.msg(desc)
                return True
        return False

    def _draw_market_buy(self, x, y, w, h):
        headers = ["物品", "单价", "操作(买5)"]
        col_w = [w * 0.40, w * 0.20, w * 0.40]
        xx = x
        for hd, cw in zip(headers, col_w):
            s = self.fonts["small"].render(hd, True, COLOR_TEXT)
            pygame.draw.rect(self.screen, COLOR_BUTTON_HOVER, (xx, y, cw, 24))
            self.screen.blit(s, (xx + 4, y + 4))
            xx += cw
        yy = y + 28
        self._market_buy_buttons = []
        # 可买：所有种子 + 肥料 + 饲料（按当季优先显示种子）
        avail = get_available_crops(self.time_mgr.season)
        others = [cid for cid in CROPS if cid not in avail]
        seeds_order = avail + others
        all_buy = []
        for cid in seeds_order:
            all_buy.append(f"{cid}_seed")
        all_buy.append("fertilizer")
        all_buy.append("animal_feed")
        for item in all_buy:
            unit = self.market.get_buy_price(item, 1)
            if unit is None:
                continue
            name = self.market.cn_name(item)
            row = [name, f"{unit}金"]
            xx = x
            season_fit = True
            if item.endswith("_seed"):
                cid = item[:-5]
                season_fit = self.time_mgr.season in CROPS[cid]["seasons"]
            for t, cw in zip(row, col_w[:2]):
                s = self.fonts["small"].render(t, True,
                    COLOR_SUCCESS if season_fit else (140, 120, 120))
                pygame.draw.rect(self.screen, (250, 246, 230), (xx, yy, cw, 26))
                self.screen.blit(s, (xx + 4, yy + 5))
                xx += cw
            b1 = pygame.Rect(xx, yy, 60, 26)
            self.renderer.draw_button(b1, "买1")
            b5 = pygame.Rect(xx + 64, yy, 80, 26)
            self.renderer.draw_button(b5, "买5")
            self._market_buy_buttons.append((b1, item, 1))
            self._market_buy_buttons.append((b5, item, 5))
            if not season_fit:
                note = self.fonts["small"].render("(非当季)", True, COLOR_WARNING)
                self.screen.blit(note, (xx + 150, yy + 5))
            yy += 30

    def _market_buy_click(self, mpx, mpy):
        for rect, item, qty in getattr(self, "_market_buy_buttons", []):
            if rect.collidepoint(mpx, mpy):
                cost, ok, desc = self.market.buy_to_inventory(self.inventory, self.gold, item, qty)
                if ok:
                    self.gold -= cost
                self.msg(desc)
                return True
        return False

    # ----------------- 铁匠铺 -----------------
    def open_smithy(self):
        self._smithy_selected = None

        def render(g, mx, my, mw, mh, r):
            tool_ids = ["hoe", "water_can", "sickle", "axe"]
            yy = my + 60
            self._smithy_buttons = []
            for tid in tool_ids:
                cur = self.tools.get(tid)
                next_lv, cost = self.tools.next_level_info(tid)
                # 卡片
                card = pygame.Rect(mx + 30, yy, mw - 60, 70)
                pygame.draw.rect(self.screen, (250, 245, 230), card, border_radius=8)
                pygame.draw.rect(self.screen, COLOR_UI_BORDER, card, 2, border_radius=8)
                name = f"{self.tools.tool_cn_name(tid)}  Lv.{cur['level']}"
                s = self.fonts["med"].render(name, True, COLOR_TEXT)
                self.screen.blit(s, (card.x + 14, card.y + 8))
                desc_s = self.fonts["small"].render(f"当前: {cur.get('desc','')}", True, COLOR_TEXT)
                self.screen.blit(desc_s, (card.x + 14, card.y + 36))
                # 升级按钮
                if next_lv:
                    btn = pygame.Rect(card.x + card.width - 150, card.y + 20, 130, 30)
                    txt = f"升级({cost}金) → Lv{next_lv['level']}"
                    r.draw_button(btn, txt, selected=self.gold >= cost)
                    self._smithy_buttons.append((btn, tid))
                    next_s = self.fonts["small"].render(f"升级后: {next_lv['desc']}", True, (90, 70, 40))
                    self.screen.blit(next_s, (card.x + 14, card.y + 50))
                else:
                    s = self.fonts["small"].render("(已满级)", True, COLOR_WARNING)
                    self.screen.blit(s, (card.x + card.width - 100, card.y + 26))
                yy += 84

        def click(g, mpx, mpy, btn):
            for b, tid in getattr(self, "_smithy_buttons", []):
                if b.collidepoint(mpx, mpy):
                    ok, cost, desc = self.tools.upgrade(tid, self.gold)
                    if ok:
                        self.gold -= cost
                    self.msg(desc)
                    return True
            return False

        self.open_modal("铁匠铺 - 升级工具", render, click)

    # ----------------- 建造/扩建菜单 -----------------
    def open_build(self):
        self._build_buttons_registry = None
        self._pending_building = None  # 玩家点"放置X"后设为 building_id，然后在地图上点

        def render(g, mx, my, mw, mh, r):
            yy = my + 60
            title = self.fonts["med"].render("建造动物建筑（选择后在地图空地上点击放置）", True, COLOR_TEXT)
            self.screen.blit(title, (mx + 30, yy))
            yy += 34
            self._build_buttons = []
            for bid, data in BUILDINGS.items():
                row = pygame.Rect(mx + 30, yy, mw - 60, 56)
                pygame.draw.rect(self.screen, (250, 245, 230), row, border_radius=6)
                pygame.draw.rect(self.screen, COLOR_UI_BORDER, row, 2, border_radius=6)
                # 建筑样例小方块
                pygame.draw.rect(self.screen, data["color"], (row.x + 10, row.y + 10, 40, 36))
                pygame.draw.rect(self.screen, data["roof_color"],
                                 (row.x + 6, row.y + 6, 48, 8))
                info = f"{data['cn_name']}  占地 {data['size'][0]}x{data['size'][1]}  " \
                       f"最多 {data['max_animals']} 只 {ANIMALS[data['animal']]['cn_name']}"
                s1 = self.fonts["small"].render(info, True, COLOR_TEXT)
                self.screen.blit(s1, (row.x + 60, row.y + 8))
                price_s = self.fonts["small"].render(f"花费 {data['build_cost']} 金", True, COLOR_WARNING)
                self.screen.blit(price_s, (row.x + 60, row.y + 30))
                btn = pygame.Rect(row.x + row.width - 120, row.y + 12, 100, 30)
                r.draw_button(btn, "放置", selected=self._pending_building == bid)
                self._build_buttons.append((btn, bid))
                yy += 66
            # 扩地
            yy += 10
            exp = pygame.Rect(mx + 30, yy, mw - 60, 56)
            pygame.draw.rect(self.screen, (240, 240, 250), exp, border_radius=6)
            pygame.draw.rect(self.screen, COLOR_UI_BORDER, exp, 2, border_radius=6)
            info = f"扩展农田  当前 {self.farm.cols}x{self.farm.rows}  "
            if self.farm.can_expand():
                info += f"花费 {self.farm.expand_cost()} 金"
            else:
                info += "已达最大"
            s1 = self.fonts["small"].render(info, True, COLOR_TEXT)
            self.screen.blit(s1, (exp.x + 20, exp.y + 10))
            tip = self.fonts["small"].render(
                "每次 +1 列 或 +1 行（优先扩列）。", True, (80, 80, 100))
            self.screen.blit(tip, (exp.x + 20, exp.y + 30))
            btn = pygame.Rect(exp.x + exp.width - 120, exp.y + 12, 100, 30)
            r.draw_button(btn, "扩地", selected=self.farm.can_expand() and self.gold >= self.farm.expand_cost())
            self._expand_btn = btn
            if self._pending_building:
                tip2 = self.fonts["small"].render(
                    f"[正在放置 {BUILDINGS[self._pending_building]['cn_name']}] 请在画面地图上点击空地放置，或点此取消：",
                    True, COLOR_SUCCESS
                )
                ty = my + mh - 44
                self.screen.blit(tip2, (mx + 30, ty))
                cancel = pygame.Rect(mx + mw - 160, ty - 4, 130, 26)
                r.draw_button(cancel, "取消放置")
                self._cancel_place_btn = cancel

        def click(g, mpx, mpy, btn):
            # 1. 取消放置
            cp = getattr(self, "_cancel_place_btn", None)
            if cp and cp.collidepoint(mpx, mpy):
                self._pending_building = None
                return True
            # 2. 扩地
            if getattr(self, "_expand_btn", None) and self._expand_btn.collidepoint(mpx, mpy):
                ok, cost = self.farm.expand(self.gold)
                if ok:
                    self.gold -= cost
                    self.msg(f"农田扩展成功！花费 {cost} 金，当前 {self.farm.cols}x{self.farm.rows}")
                else:
                    self.msg(f"扩地失败：需要 {cost} 金 或 已达最大。")
                return True
            # 3. 选择建造
            for b, bid in getattr(self, "_build_buttons", []):
                if b.collidepoint(mpx, mpy):
                    self._pending_building = bid if self._pending_building != bid else None
                    return True
            # 4. 点地图：放置建筑
            if self._pending_building is not None:
                gp = self.farm.point_to_grid(mpx, mpy)
                if gp:
                    ok, cost = self.animal_farm.build(self._pending_building, *gp, self.gold)
                    if ok:
                        self.gold -= cost
                        self.msg(f"建造 {BUILDINGS[self._pending_building]['cn_name']} 成功，花费 {cost} 金。")
                        self._pending_building = None
                    else:
                        self.msg(f"无法在此建造（金币不足 / 位置不合适），需要 {cost} 金。")
                    return True
            return False

        self.open_modal("建造 / 扩建", render, click)

    # ----------------- 动物管理菜单 -----------------
    def open_animal(self):
        def render(g, mx, my, mw, mh, r):
            yy = my + 55
            # 顶部批量操作
            col_btns = []
            feed_all = pygame.Rect(mx + 20, yy, 140, 30)
            clean_all = pygame.Rect(mx + 170, yy, 140, 30)
            collect = pygame.Rect(mx + 320, yy, 160, 30)
            r.draw_button(feed_all, f"喂食全部(消耗饲料)")
            r.draw_button(clean_all, f"清洁全部")
            r.draw_button(collect, f"收集全部产出")
            self._animal_top_btns = [
                (feed_all, "feed"), (clean_all, "clean"), (collect, "collect")
            ]
            yy += 48
            # 逐个建筑
            if not self.animal_farm.buildings:
                s = self.fonts["small"].render("（还没有任何动物建筑，请先去“建造”菜单修建鸡舍/牛棚/鱼塘）", True, COLOR_WARNING)
                self.screen.blit(s, (mx + 24, yy + 8))
                return
            self._animal_buy_btns = []
            for bi, b in enumerate(self.animal_farm.buildings):
                card = pygame.Rect(mx + 20, yy, mw - 40, 120)
                pygame.draw.rect(self.screen, (250, 245, 230), card, border_radius=6)
                pygame.draw.rect(self.screen, COLOR_UI_BORDER, card, 2, border_radius=6)
                # 建筑样例小图
                bdata = b.data
                pygame.draw.rect(self.screen, bdata["color"], (card.x + 10, card.y + 10, 60, 50))
                pygame.draw.rect(self.screen, bdata["roof_color"],
                                 (card.x + 6, card.y + 6, 68, 8))
                info = f"{b.name_cn}  位置 ({b.origin_gx},{b.origin_gy})  " \
                       f"{len(b.animals)}/{bdata['max_animals']} 只 {ANIMALS[b.animal_kind_id]['cn_name']}"
                s1 = self.fonts["med"].render(info, True, COLOR_TEXT)
                self.screen.blit(s1, (card.x + 80, card.y + 10))
                # 动物列表
                ay = card.y + 40
                for i, a in enumerate(b.animals[:8]):
                    s = self.fonts["small"].render(
                        f"{a.name} 饱{int(a.hunger)} 洁{int(a.clean)} 病{'是' if a.is_sick else '否'}",
                        True, COLOR_WARNING if a.is_sick else COLOR_TEXT)
                    self.screen.blit(s, (card.x + 80, ay))
                    ay += 16
                # 买动物按钮
                can_buy = len(b.animals) < b.data["max_animals"]
                abtn = pygame.Rect(card.x + card.width - 150, card.y + 12, 130, 30)
                data_animal = ANIMALS[b.animal_kind_id]
                txt = f"买1只({data_animal['buy_cost']}金)" if can_buy else "(已满)"
                r.draw_button(abtn, txt, selected=can_buy and self.gold >= data_animal["buy_cost"])
                self._animal_buy_btns.append((abtn, bi))
                # 本建筑单独喂食/清洁/收集
                fbtn = pygame.Rect(card.x + card.width - 310, card.y + card.height - 40, 90, 26)
                cbtn = pygame.Rect(card.x + card.width - 212, card.y + card.height - 40, 90, 26)
                cobtn = pygame.Rect(card.x + card.width - 114, card.y + card.height - 40, 104, 26)
                r.draw_button(fbtn, "喂食本舍")
                r.draw_button(cbtn, "清洁本舍")
                r.draw_button(cobtn, "收集本舍")
                self._animal_buy_btns.append((fbtn, f"b{bi}_feed"))
                self._animal_buy_btns.append((cbtn, f"b{bi}_clean"))
                self._animal_buy_btns.append((cobtn, f"b{bi}_collect"))
                yy += 130

        def click(g, mpx, mpy, btn):
            for b, action in getattr(self, "_animal_top_btns", []):
                if b.collidepoint(mpx, mpy):
                    if action == "feed":
                        feed_have = self.inventory.get("animal_feed", 0)
                        if feed_have <= 0:
                            self.msg("没有饲料，先去市场买入。")
                            return True
                        fed, used = self.animal_farm.feed_all_buildings(feed_have)
                        if used > 0:
                            self.inventory["animal_feed"] = feed_have - used
                            if self.inventory["animal_feed"] <= 0:
                                del self.inventory["animal_feed"]
                        self.msg(f"喂食完成：喂了 {fed} 只，消耗饲料 {used} 份。")
                    elif action == "clean":
                        cleaned = self.animal_farm.clean_all_buildings()
                        self.msg(f"清洁完成：共清洁 {cleaned} 只动物。")
                    elif action == "collect":
                        products = self.animal_farm.collect_all_products()
                        if products:
                            for pid, qty in products:
                                self.inventory[pid] = self.inventory.get(pid, 0) + qty
                            summary = "、".join([f"{_item_cn_name(p)}x{q}" for p, q in products])
                            self.msg(f"收集产出：{summary}")
                        else:
                            self.msg("还没有成熟的产出。")
                    return True
            for b, payload in getattr(self, "_animal_buy_btns", []):
                if b.collidepoint(mpx, mpy):
                    if isinstance(payload, int):
                        # 买动物
                        bi = payload
                        bldg = self.animal_farm.buildings[bi]
                        ok, cost, extra = self.animal_farm.buy_animal(bldg, self.gold)
                        if ok:
                            self.gold -= cost
                            self.msg(f"购入 1 只{ANIMALS[bldg.animal_kind_id]['cn_name']}({extra.name})，花费 {cost} 金。")
                        else:
                            if extra == "full":
                                self.msg(f"{bldg.name_cn} 已满员。")
                            else:
                                self.msg(f"金币不足，需要 {cost} 金。")
                    elif isinstance(payload, str):
                        kind, _, bindex = payload.partition("_")
                        if not kind.startswith("b"):
                            continue
                        bi = int(kind[1:])
                        bldg = self.animal_farm.buildings[bi]
                        if bindex == "feed":
                            have = self.inventory.get("animal_feed", 0)
                            if have <= 0:
                                self.msg("没有饲料。")
                                return True
                            f, u = bldg.feed_all(have)
                            if u > 0:
                                self.inventory["animal_feed"] = have - u
                                if self.inventory["animal_feed"] <= 0:
                                    del self.inventory["animal_feed"]
                            self.msg(f"{bldg.name_cn} 喂了 {f} 只，消耗饲料 {u}。")
                        elif bindex == "clean":
                            cl = bldg.clean_all()
                            self.msg(f"{bldg.name_cn} 清洁了 {cl} 只。")
                        elif bindex == "collect":
                            ps = bldg.collect_products()
                            if ps:
                                for pid, qty in ps:
                                    self.inventory[pid] = self.inventory.get(pid, 0) + qty
                                s = "、".join([f"{_item_cn_name(p)}x{q}" for p, q in ps])
                                self.msg(f"{bldg.name_cn} 收集：{s}")
                            else:
                                self.msg(f"{bldg.name_cn} 暂无可收集产出。")
                    return True
            return False

        self.open_modal("动物管理", render, click)

    # ----------------- 任务列表 -----------------
    def open_quests(self):
        def render(g, mx, my, mw, mh, r):
            list_ = self.npc_mgr.list_active_quests()
            yy = my + 60
            if not list_:
                s = self.fonts["small"].render("（暂无接取中的任务，走到村民旁边按 Q 与村民对话接任务）", True, COLOR_TEXT)
                self.screen.blit(s, (mx + 30, yy))
                return
            for npc_name, q in list_:
                card = pygame.Rect(mx + 30, yy, mw - 60, 76)
                pygame.draw.rect(self.screen, (250, 245, 230), card, border_radius=6)
                pygame.draw.rect(self.screen, COLOR_UI_BORDER, card, 2, border_radius=6)
                lines = [
                    f"委托人：{npc_name}",
                    f"任务：送 {q.qty} 个 {_item_cn_name(q.item_id)}（背包有 {self.inventory.get(q.item_id, 0)}）",
                    f"截止：{q.deadline_text()}    奖励：{q.reward_gold} 金",
                ]
                if q.is_overdue(self.time_mgr):
                    lines.append("⚠ 任务已过期！")
                y0 = card.y + 8
                for ln in lines:
                    s = self.fonts["small"].render(ln, True,
                        COLOR_WARNING if "过期" in ln else COLOR_TEXT)
                    self.screen.blit(s, (card.x + 16, y0))
                    y0 += 18
                yy += 86

        self.open_modal("进行中的任务", render)

    # ============================================================
    #  主循环
    # ============================================================
    def add_gold(self, n):
        self.gold += n

    def run(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            self._handle_events()
            if not self.modal:
                self._update_world(dt)
            # 渲染
            self.screen.fill((30, 30, 30))
            self.renderer.draw_world(self)
            # 标题 FPS
            if False:
                fps = int(self.clock.get_fps())
                pygame.display.set_caption(f"像素农场主 - {fps} FPS")
            pygame.display.flip()
        pygame.quit()
        sys.exit(0)

    # ------------- 键盘状态 -------------
    def _pressed_keys(self):
        keys_pressed = pygame.key.get_pressed()
        k = {}
        k["left"] = keys_pressed[pygame.K_LEFT] or keys_pressed[pygame.K_a]
        k["right"] = keys_pressed[pygame.K_RIGHT] or keys_pressed[pygame.K_d]
        k["up"] = keys_pressed[pygame.K_UP] or keys_pressed[pygame.K_w]
        k["down"] = keys_pressed[pygame.K_DOWN] or keys_pressed[pygame.K_s]
        return k

    # ------------- 事件 -------------
    def _handle_events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                # 先尝试自动保存
                ok, err = self.save_mgr.save_game(self)
                self.running = False
                return
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if self.modal:
                    if self.modal_click and self.modal_click(self, ev.pos[0], ev.pos[1], ev.button):
                        continue
                    # 点右上角关闭
                    mw, mh = 780, 480
                    mx = (SCREEN_WIDTH - mw) // 2
                    my = (SCREEN_HEIGHT - mh) // 2
                    close_rect = pygame.Rect(mx + mw - 36, my + 6, 30, 26)
                    if close_rect.collidepoint(ev.pos):
                        self.close_modal()
                        continue
                else:
                    # 非菜单：左键=使用当前工具（面向玩家朝向）
                    self.use_current_on_front()
            if ev.type == pygame.KEYDOWN:
                if self.modal:
                    if ev.key == pygame.K_ESCAPE:
                        self.close_modal()
                        continue
                    if self.modal_key and self.modal_key(self, ev):
                        continue
                    continue
                # 无菜单下的热键
                if ev.key in (pygame.K_ESCAPE,):
                    self._ask_exit_confirm()
                    continue
                if ev.key == pygame.K_SPACE:
                    self.use_current_on_front()
                    continue
                if ev.key == pygame.K_1:
                    self.player.select_tool("hoe")
                    continue
                if ev.key == pygame.K_2:
                    self.player.select_tool("water_can")
                    continue
                if ev.key == pygame.K_3:
                    self.player.select_tool("sickle")
                    continue
                if ev.key == pygame.K_4:
                    self.player.select_tool("axe")
                    continue
                if ev.key == pygame.K_f:
                    self.player.select_fertilizer()
                    if self.inventory.get("fertilizer", 0) <= 0:
                        self.msg("背包里没有肥料，去市场(M)买入。")
                    else:
                        self.msg("进入施肥模式，对着作物按空格/左键施肥。")
                    continue
                if ev.key == pygame.K_r:
                    filled = self.tools.refill_water()
                    cap = self.tools.get("water_can")["capacity"]
                    self.msg(f"给泉水壶，加了 {filled} 单位水。当前 {self.tools.water_amount}/{cap}")
                    continue
                if ev.key in (pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8, pygame.K_9, pygame.K_0):
                    # 快速选择种子：按库存中的顺序，优先当季
                    self._quick_select_seed(ev.key)
                    continue
                if ev.key == pygame.K_q:
                    self.npc_mgr.interact_nearest(
                        self.player.x, self.player.y, self.inventory, self.time_mgr,
                        self.add_gold, self.msg
                    )
                    continue
                if ev.key == pygame.K_m:
                    self._open_market()
                    continue
                if ev.key == pygame.K_t:
                    self.open_smithy()
                    continue
                if ev.key == pygame.K_b:
                    self.open_build()
                    continue
                if ev.key == pygame.K_a:
                    self.open_animal()
                    continue
                if ev.key == pygame.K_j:
                    self.open_quests()
                    continue
                if ev.key == pygame.K_h:
                    self.open_help()
                    continue
                if ev.key == pygame.K_s:
                    ok, err = self.save_mgr.save_game(self)
                    if ok:
                        self.msg("✓ 游戏已保存到 farm_save.json")
                    else:
                        self.msg(f"保存失败：{err}")
                    continue
                if ev.key == pygame.K_l:
                    self._ask_load_confirm()
                    continue
                if ev.key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
                    self.time_speed = min(16.0, self.time_speed * 2)
                    self.msg(f"时间速度：x{self.time_speed}")
                    continue
                if ev.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    self.time_speed = max(0.25, self.time_speed / 2)
                    self.msg(f"时间速度：x{self.time_speed}")
                    continue

    def _quick_select_seed(self, key):
        idx = {pygame.K_5: 0, pygame.K_6: 1, pygame.K_7: 2, pygame.K_8: 3,
               pygame.K_9: 4, pygame.K_0: 5}[key]
        season = self.time_mgr.season
        # 收集有库存的种子，优先当季
        owned = [k for k in self.inventory if k.endswith("_seed") and self.inventory[k] > 0]
        owned.sort(key=lambda k: (0 if (k[:-5] in CROPS and season in CROPS[k[:-5]]["seasons"]) else 1, k))
        if idx < len(owned):
            seed = owned[idx]
            cid = seed[:-5]
            self.player.select_seed(cid)
            self.msg(f"选择了播种：{CROPS[cid]['cn_name']}（库存 {self.inventory[seed]}）")
        else:
            self.msg(f"没有第 {idx+1} 个可用种子，先去市场(M)购买。")

    def _ask_exit_confirm(self):
        def render(g, mx, my, mw, mh, r):
            lines = [
                "确定要退出游戏吗？",
                "",
                "  - 按 S 键可随时保存，退出时也会自动保存。",
            ]
            yy = my + 120
            for ln in lines:
                s = self.fonts["med"].render(ln, True, COLOR_TEXT)
                self.screen.blit(s, (mx + 60, yy))
                yy += 40
            by = my + mh - 100
            bye = pygame.Rect(mx + 80, by, 180, 40)
            r.draw_button(bye, "保存并退出")
            bre = pygame.Rect(mx + mw - 260, by, 180, 40)
            r.draw_button(bre, "继续游戏")
            self._exit_btns = [("quit", bye), ("resume", bre)]

        def click(g, mpx, mpy, btn):
            for k, r in getattr(self, "_exit_btns", []):
                if r.collidepoint(mpx, mpy):
                    if k == "quit":
                        ok, err = self.save_mgr.save_game(self)
                        self.msg("已自动保存。" if ok else f"保存失败: {err}")
                        self.running = False
                    self.close_modal()
                    return True
            return False

        def key(g, ev):
            if ev.key == pygame.K_RETURN or ev.key == pygame.K_y:
                ok, err = self.save_mgr.save_game(self)
                self.msg("已自动保存。" if ok else f"保存失败: {err}")
                self.running = False
                self.close_modal()
                return True
            return False

        self.open_modal("退出确认", render, click, key)

    def _ask_load_confirm(self):
        if not self.save_mgr.exists():
            self.msg("没有找到存档文件（farm_save.json）。")
            return

        def render(g, mx, my, mw, mh, r):
            yy = my + 100
            lines = [
                "读取存档将覆盖当前进度，确定继续？",
                "",
                f"存档路径：{os.path.abspath(self.save_mgr.path)}",
            ]
            for ln in lines:
                s = self.fonts["med"].render(ln, True, COLOR_TEXT)
                self.screen.blit(s, (mx + 60, yy))
                yy += 40
            by = my + mh - 100
            blo = pygame.Rect(mx + 80, by, 180, 40)
            r.draw_button(blo, "确认读档")
            bca = pygame.Rect(mx + mw - 260, by, 180, 40)
            r.draw_button(bca, "取消")
            self._load_btns = [("load", blo), ("cancel", bca)]

        def click(g, mpx, mpy, btn):
            for k, re in getattr(self, "_load_btns", []):
                if re.collidepoint(mpx, mpy):
                    if k == "load":
                        ok, desc = self.save_mgr.load_game(self)
                        self.msg(desc)
                    self.close_modal()
                    return True
            return False

        self.open_modal("读取存档", render, click)

    # ------------- 世界更新 -------------
    def _update_world(self, dt):
        # 移动
        keys = self._pressed_keys()
        self.player.update(dt, keys)
        # NPC
        self.npc_mgr.update(dt)
        # 时间推进
        self.time_mgr.update(dt, self.time_speed)


# ============================================================
#  入口
# ============================================================
def main():
    g = Game()
    # 若存在存档，提示读取
    if g.save_mgr.exists():
        ok, desc = g.save_mgr.load_game(g)
        if ok:
            g.messages.append("🎮 已自动读取上次存档。可随时按 S 手动保存，按 L 重新读档。")
        else:
            g.messages.append(f"存档读取失败：{desc}，已开始新游戏。")
    else:
        g.messages.append("🎮 新游戏开始！祝你在农场度过愉快的时光~")
    g.run()


if __name__ == "__main__":
    main()
