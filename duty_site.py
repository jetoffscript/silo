"""两处巡检使用同一套工时、路程和签字规则。"""
from dataclasses import dataclass


@dataclass(frozen=True)
class DutySite:
    department: str
    short: str
    site: str
    points: tuple
    roles: tuple
    material: str

    @property
    def transit(self):
        return f"去{self.site}途中"

    @property
    def check(self):
        return f"核对{self.material}交接单"


MECHANICAL = DutySite("机械部", "泵房", "下层泵房", ("运行记录", "仪表读数"),
                      ("泵房巡检员", "夜班师傅", "检修学徒"), "器材")
FARM = DutySite("农场", "苗圃", "中层苗圃", ("育苗记录", "水量读数"),
                ("育苗员", "农场代表", "灌溉工"), "苗盘")
SITES = {s.department: s for s in (MECHANICAL, FARM)}
