import json
import os
from game.constants import SAVE_FILE


class SaveManager:
    """将 Game 的所有数据保存/加载为 JSON。"""

    def __init__(self, save_path=None):
        self.path = save_path or SAVE_FILE

    def exists(self):
        return os.path.exists(self.path)

    def save_game(self, game):
        data = {
            "version": 1,
            "time": game.time_mgr.to_dict(),
            "weather": game.weather_mgr.to_dict(),
            "farm": game.farm.to_dict(),
            "animal_farm": game.animal_farm.to_dict(),
            "market": game.market.to_dict(),
            "tools": game.tools.to_dict(),
            "npcs": game.npc_mgr.to_dict(),
            "gold": game.gold,
            "inventory": game.inventory,
            "player": {
                "x": game.player.x,
                "y": game.player.y,
            },
            "messages": list(game.messages[-30:]) if hasattr(game, "messages") else [],
        }
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True, ""
        except Exception as e:
            return False, str(e)

    def load_game(self, game):
        if not self.exists():
            return False, "存档不存在"
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            return False, f"读取失败: {e}"
        try:
            game.time_mgr.load_dict(data.get("time", {}))
            game.weather_mgr.load_dict(data.get("weather", {}))
            game.farm.load_dict(data.get("farm", {}))
            game.animal_farm.load_dict(data.get("animal_farm", {}))
            game.market.load_dict(data.get("market", {}))
            game.tools.load_dict(data.get("tools", {}))
            game.npc_mgr.load_dict(data.get("npcs", {}))
            game.gold = data.get("gold", 500)
            game.inventory = dict(data.get("inventory", {}))
            pd = data.get("player", {})
            if pd:
                game.player.x = float(pd.get("x", game.player.x))
                game.player.y = float(pd.get("y", game.player.y))
            msgs = data.get("messages")
            if isinstance(msgs, list):
                game.messages = list(msgs)
            return True, "读档成功"
        except Exception as e:
            return False, f"读档异常: {e}"

    def delete_save(self):
        if self.exists():
            try:
                os.remove(self.path)
                return True
            except Exception:
                return False
        return True
