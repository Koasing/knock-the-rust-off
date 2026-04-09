from pathlib import Path
from itertools import chain
import json

from dotenv import dotenv_values

from asobiticket_entry_history import *


def load_entry_info(path: Path | str) -> dict[str, AsobiticketData]:
    if isinstance(path, str):
        path = Path(path)

    datas: list[dict[str, Any]] = []
    includes: list[dict[str, Any]] = []
    for json_file in path.glob("*.json"):
        with open(json_file, encoding="utf-8") as fd:
            d = json.load(fd)

            if isinstance(d["data"], dict):
                datas.append(d["data"])
            else:
                datas.extend(d["data"])

            includes.extend(d["included"])

    pool = dict([(d["id"], AsobiticketData.from_dict(d)) for d in chain(datas, includes)])

    for v in pool.values():
        update_relationships(v, pool)
    for v in pool.values():
        v.relationships.propagate(v)

    return pool


def relationship_mapping(pool: dict[str, AsobiticketData]) -> list[Tour]:
    user = [v for v in pool.values() if isinstance(v, User)]
    notices = [v for v in pool.values() if isinstance(v, Notice)]
    booths = [v for v in pool.values() if isinstance(v, Booth)]
    tours = [v for v in pool.values() if isinstance(v, Tour)]
    receptions = [v for v in pool.values() if isinstance(v, Reception)]
    entries = [v for v in pool.values() if isinstance(v, Entry)]
    choices = [v for v in pool.values() if isinstance(v, Choice)]
    acts = [v for v in pool.values() if isinstance(v, Act)]
    seats = [v for v in pool.values() if isinstance(v, Seat)]
    seat_plans = [v for v in pool.values() if isinstance(v, SeatPlan)]
    seat_plan_choices = [v for v in pool.values() if isinstance(v, SeatPlanChoice)]

    for entry in entries:
        entry.rel_tour = entry.relationships.reception.relationships.tour

        # 응모내에 존재하는 공연+좌석종류 선택지 조합에서 공연 종류를 긁어온다.
        _acts = set([choice.relationships.act for choice in entry.relationships.choices])
        # 하나의 응모에서는 하나의 공연만 존재해야 함
        assert len(_acts) == 1, f"Entry {entry.attributes.entry_number} has multiple acts."
        entry.rel_act = _acts.pop()

        if not hasattr(entry.rel_act, "rel_entries") or getattr(entry.rel_act, "rel_entries") is None:
            setattr(entry.rel_act, "rel_entries", [])
        entry.rel_act.rel_entries.append(entry)

    for reception in receptions:
        reception.rel_acts = list(set([entry.rel_act for entry in reception.backlinks.entry]))
        # 공연 개연시간으로 정렬한다.
        reception.rel_acts.sort(key=lambda act: act.attributes.performance_starts_at)

        for act in reception.rel_acts:
            if not hasattr(act, "rel_receptions") or getattr(act, "rel_receptions") is None:
                setattr(act, "rel_receptions", [])
            act.rel_receptions.append(reception)

    for tour in tours:
        tour.rel_acts = list(set(sum([reception.rel_acts for reception in tour.backlinks.reception], [])))
        tour.rel_acts.sort(key=lambda act: act.attributes.performance_starts_at)

        for act in tour.rel_acts:
            if not hasattr(act, "rel_tour") or getattr(act, "rel_tour") is None:
                act.rel_tour = tour
            else:
                assert act.rel_tour is tour, f"Act {act.attributes.name} assigned to multiple tours"

    for act in acts:
        # 응모기간 및 응모내역을 접수일자 순으로 정렬한다.
        act.rel_entries.sort(key=lambda entry: entry.attributes.created_at)
        if not hasattr(act, "rel_receptions") or getattr(act, "rel_receptions") is None:
            print(f"no_reception: {act.id} {act.attributes.name}")
        else:
            act.rel_receptions.sort(key=lambda r: r.attributes.entry_period_starts_at)

    # 투어 개최시기(첫 공연) 기준으로 정렬
    tours.sort(key=lambda tour: tour.rel_acts[0].attributes.performance_starts_at)

    return tours


def print_list(tours: list[Tour]):
    for tour in tours:
        print(tour.name)

        for act in tour.acts:
            print(f"    └ {act.name}")

            for e in act.entries:
                if e.status == 'lost':
                    print(f"        └ {e.reception.name} - LOST")
                elif e.status == 'canceled':
                    print(f"        └ {e.reception.name} - CANCELED")
                elif e.status == 'won_paid':
                    for c in e.choices:
                        if c.won:
                            print(f"        └ {e.reception.name} - {c.position} {c.seat.name} - {e.amount} JPY PAID")
                        else:
                            print(f"        └ {e.reception.name} - {c.position} {c.seat.name} - LOST")
                else:
                    for c in e.choices:
                        print(f"        └ {e.reception.name} - {c.position} {c.seat.name} - {e.amount} JPY BEFORE_LOTTRY")

        print()


if __name__ == '__main__':
    env = dotenv_values(".env")
    accounts = env.get("ASOBITICKET_HAR", "")

    if len(accounts) > 0:
        accounts = [account.strip() for account in accounts.split(",")]

    pools = [load_entry_info(p) for p in accounts]
    tours = [relationship_mapping(p) for p in pools]
    receptions = [[v for v in pool.values() if isinstance(v, Reception)] for pool in pools]
    acts = [[v for v in pool.values() if isinstance(v, Act)] for pool in pools]

