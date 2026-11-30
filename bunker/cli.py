"""18 号地堡 · 单人文字试玩。启动方式见 README。"""
import argparse
from datetime import datetime
import os
import secrets
from pathlib import Path
import sys

from bunker.paths import ROOT
from bunker.simulation.checkpoint import restore, save
from bunker.simulation.dispatch import END, MORNING
from bunker.simulation.game import EXAMPLE, HELP, RESIDENTS, SHIFT_END, SHIFT_MINUTE, Game, parse_letters
from bunker.simulation.handover import CLOSE_MINUTE, OPEN_MINUTE
from bunker.agents.inference import MODEL_ID, MODEL_REVISION, load_responder
from bunker.simulation.revision import ORDERS as REVISION_ORDERS
from bunker.simulation.term import DURATIONS
from bunker.simulation.world import ROSTER, ARCHIVIST, DEFAULT_PROFILES, READER, SHIRLEY, WORKER


def show_replies(replies, when):
    for name, answer in replies.items():
        line = f"{name} → 市长　{answer}" if answer else f"{name}　私信已送达，生成回应失败（详见日志）。"
        print(f"{when}　{line}", flush=True)


def show_reports(game):
    if not game.reports:
        return
    # The pending queue is the unread suffix of the mayor's report ledger.
    ledger = [m for m in game.mayor_mail if m.get("kind") == "world_report"]
    pending = ledger[-len(game.reports) :]
    for i, (sender, report) in enumerate(game.reports):
        when = "此前"
        if i < len(pending) and (pending[i]["from"], pending[i]["text"]) == (sender, report):
            when = pending[i].get("time", when)
        print(f"{when}　{sender} → 市长　{report}")
    game.emit("reports_displayed", count=len(game.reports))
    game.reports.clear()


def resolve_command(entry, options):
    if not entry.isdecimal():
        return entry
    for number, command in enumerate(options, 1):
        if entry == str(number):
            return command
    raise ValueError("请输入当前菜单的编号，或直接写信。")


def play(game, save_path=None):
    print(f"{HELP} 输入“办事”看可执行命令，“收件箱”查信，“日程”查时间，“等候”推进一分钟，“下一项日程”快进，“存档”保存进度，q 结束。")
    refresh = True
    while True:
        if refresh:
            suggestions = options = game.suggest_options()
            for i, command in enumerate(options, 1):
                print(f"{i}　{command}")
            if game.term.command and not game.term.closed:
                print("排班单已发。输入“下一项日程”查看回签或首班点名。")
            elif game.term.closed:
                if game.pump.opened >= 0 and not game.pump.closed:
                    print(f"{game.pump.spec.short}巡检进行中。输入“等到来信”查看申请或巡检回执，“日程”查看期限。")
                elif game.desk_shift.remaining(game):
                    print("第三班已点名。输入“下一项日程”查看交接与开工回执。")
                elif game.ticket_watch.remaining(game):
                    print("输入“下一项日程”快进到下一次对账，或“等到来信”在市长收件时停下。")
                elif game.desk_shift.phase == 3:
                    print("交接结束。输入“收件箱”查看交接簿和开工回执。")
                elif game.night.done and game.revision.pending_shift(game):
                    print("夜班点名册已送达。输入“下一项日程”到第三班点名。")
                elif game.night.done:
                    print("夜班点名册已送达。输入“收件箱”查来信，或输入“复盘”看登记记录。")
                else:
                    print("输入“等到来信”在收到消息时停下，或输入“等到天亮”直接等到夜班晨报。")
            elif options and options[0] in DURATIONS:
                print("试行一班的协议已签，可决定下一班的排班期限。")
            elif game.petition.pending:
                print("联名收件窗口仍开放。输入“等到来信”推进至截止。")
            elif game.council.proposal == "待联署":
                print("修订案已送达另外两层。输入“等候”看他们是否签署。")
            elif game.council.votes and options:
                print("你可以受理一份协调申请。由提出申请的代表决定是否修订联班方案。")
            elif game.council.votes:
                print("两日值班结束。输入“复盘”读值班纪要，“存档”留存这条分支，或 q 离开。")
            elif game.dispatch.closed:
                print("检修已结单。三层分别表态后，你会收到一份具名纪要。")
            elif not options:
                print("暂时没有可用的建议，可以直接写信。")
            refresh = False
        try:
            entry = input(f"\n{game.clock()}　市长（编号或命令）> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if entry in {"退出", "q", "quit"}:
            return
        if not entry:
            continue
        if entry in {"办事", "建议"}:
            options = game.pending_orders() if entry == "办事" else suggestions
            game.emit("desk_menu", source=entry, options=options)
            for i, command in enumerate(options, 1):
                print(f"{i}　{command}")
            if not options:
                print("暂时没有待办。可以自由写信，或输入“下一项日程”。")
            continue
        if entry == "存档":
            if save_path is None:
                print("当前会话没有存档路径。")
            else:
                try:
                    save(game, save_path)
                except OSError as error:
                    print(f"存档失败：{error}")
                else:
                    print(f"存档　{save_path}")
            continue
        if entry.startswith("预览 "):
            try:
                for item in game.preview(resolve_command(entry[3:].strip(), options)):
                    print(item)
            except ValueError as error:
                print(error)
            continue
        if entry in {"帮助", "?"}:
            print("办事 / 建议　查看当前可执行的事务，或回到建议菜单；可以输入编号执行")
            print("通讯录 / 收件箱 / 发件箱 / 往来 雪莉 / 复盘　查市长的记录")
            print("日程 / 等候 / 等到来信 / 下一项日程 / 等到天亮　推进值班")
            print("预览 2 或 预览 给农场值班员：同意张贴。　核对收件人与命令，时钟停住")
            print("存档 / q　保存或离开")
            continue
        if entry == "时间":
            print(game.clock())
            continue
        if entry == "日程":
            if game.term.command and not game.term.closed:
                print(f"{game.clock(game.term.start+3-game.minutes)} 回签登记　{game.clock(game.term.start+4-game.minutes)} 首班点名")
            elif game.term.closed:
                for minute, label in game.pump.calendar(game):
                    print(f"{game.clock(minute - game.minutes)} {label}")
                for minute, label in zip(game.night.milestones(), ("第二班点名", "夜班晨报")):
                    if minute > game.minutes:
                        print(f"{game.clock(minute - game.minutes)} {label}")
                if game.revision.pending_shift(game):
                    print(f"{game.clock(game.revision.roll_at(game) - game.minutes)} 第三班点名")
                elif game.desk_shift.remaining(game):
                    print(f"{game.clock(game.desk_shift.remaining(game))} 第三班交接与开工登记结束")
                elif game.ticket_watch.remaining(game):
                    print(f"{game.clock(game.ticket_watch.remaining(game))} 交接单对账")
                elif game.night.done:
                    print("夜班已结束，晨报已送达。")
            elif game.petition.pending:
                deadline = game.clock(game.petition.due - game.minutes)
                print(f"{deadline} 联名收件截止")
            elif game.council.proposal == "待联署":
                print(f"{game.clock(1)} 汇总修订案签署情况")
            elif game.dispatch.closed:
                if game.council_orders():
                    print("今天的检修已结单。输入“办事”查看可办理的议事。")
                else:
                    print("两日值班结束，输入“复盘”查阅纪要。")
            elif game.dispatch.opened:
                print("08:05、08:07 现场检修　08:08 跨部门核对　08:10 结单")
            else:
                print("13:10 机械部换班　13:20 传阅交班单　13:30 封单，然后可输入“下一天”")
            if game.handover.orders():
                print("可下达：" + " / ".join(game.handover.orders()))
            continue
        if entry == "通讯录":
            for dept, label in (("IT部","上层 IT 部"),("农场","中层农场"),("机械部","下层机械部")):
                print(label + "　" + "、".join(n for n in ROSTER if ROSTER[n]["部门"] == dept))
            continue
        if entry in {"收件箱", "发件箱", "往来", "复盘"} or entry.startswith("往来 "):
            letters = game.mayor_mail
            if entry.startswith("往来 "):
                contact = entry[3:].strip()
                if contact not in RESIDENTS:
                    print(f"通讯录中没有“{contact}”。输入“通讯录”查姓名。")
                    continue
                letters = [m for m in letters if contact in (m["from"], m["to"])]
            elif entry == "复盘":
                print(f"值班纪要　{game.clock()}")
                if game.revision.decision:
                    print(f"{game.clock(game.revision.issued-game.minutes)}　排班登记　{game.revision.decision}")
                letters = [m for m in letters if m.get("kind") == "world_report"]
            elif entry != "往来":
                direction = "to" if entry == "收件箱" else "from"
                letters = [m for m in letters if m[direction] == "市长"]
            for mail in letters:
                print(f"{mail.get('time','此前')}　{mail['from']} → {mail['to']}　{mail['text']}")
            if not letters:
                print("暂无记录。")
            continue
        if entry in {"等候", "等到交班结束", "下一项日程", "等到来信", "等到天亮"}:
            if entry == "等到天亮" and (not game.term.closed or game.night.done):
                print("当前没有待交的夜班晨报。")
                continue
            schedule = (
                (MORNING + 5, MORNING + 7, MORNING + 8, MORNING + 9, END)
                if game.dispatch.opened
                else (SHIFT_MINUTE, SHIFT_END, OPEN_MINUTE, CLOSE_MINUTE)
            )
            if game.council.proposal == "待联署":
                schedule = (game.minutes + 1,)
            if game.petition.pending:
                schedule = (game.petition.due,)
            if game.term.command and not game.term.closed:
                schedule = (game.term.start + 3, game.term.start + 4)
            elif game.term.closed:
                schedule = game.night.milestones()
                if game.revision.pending_shift(game):
                    schedule += (game.revision.roll_at(game),)
                elif game.desk_shift.remaining(game):
                    schedule += (game.minutes + game.desk_shift.remaining(game),)
                elif game.ticket_watch.remaining(game):
                    schedule += (game.minutes + game.ticket_watch.remaining(game),)
                if game.receipt_followup and game.pump.kit and not game.pump.kit.signed:
                    schedule += (game.revision.roll_at(game)+720,)
                schedule = sorted((*schedule, *(t for t,_ in game.pump.calendar(game))))
            target = next((t for t in schedule if t > game.minutes), game.minutes)
            ticks = {
                "等候": 1,
                "等到天亮": game.night.milestones()[-1] - game.minutes,
                "等到交班结束": SHIFT_END - game.minutes,
                "下一项日程": target - game.minutes,
                "等到来信": schedule[-1] - game.minutes,
            }[entry]
            if ticks <= 0:
                print("交班已结束。")
                continue
            for _ in range(ticks):
                game.wait()
                if entry == "等到来信" and game.reports:
                    break
            show_reports(game)
            refresh = True
            continue
        try:
            command = resolve_command(entry, options)
            if entry.isdecimal():
                game.emit("menu_selected", number=int(entry), command=command)
            replies = game.turn(command)
            if command in REVISION_ORDERS:
                print(f"{game.clock(game.revision.issued-game.minutes)}　排班登记　{command}")
        except ValueError as error:
            print(error)
            continue
        show_replies(replies, game.clock(-1))
        show_reports(game)
        refresh = True


def main():
    parser = argparse.ArgumentParser(description="第 1 天 · 市长的两封私信")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="运行刚才试玩的原始命令")
    mode.add_argument("--command", help="执行一条私信命令后退出")
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    parser.add_argument("--advance", type=int, default=0, metavar="分钟", help="发信后继续推进的分钟数")
    parser.add_argument("--api-base", help="可选的聊天模型 API 基址，例如 http://127.0.0.1:8080/v1")
    parser.add_argument("--api-model", help="与 --api-base 搭配的服务端模型名，可通过 SILO_API_KEY 提供密钥")
    parser.add_argument("--receipt-copy", action=argparse.BooleanOptionalAction, default=None, help="在交接台留存缺签回执副本")
    comm = parser.add_mutually_exclusive_group()
    comm.add_argument("--free-contact", dest="free_contact", action="store_true", help="开放居民自主通信")
    comm.add_argument("--no-free-contact", dest="free_contact", action="store_false", help="关闭居民自主通信，保留原有业务通知")
    parser.set_defaults(free_contact=None)
    parser.add_argument("--duty-site", choices=("农场", "机械部"), help="本班巡检部门，可在发单前选择")
    parser.add_argument("--residents", type=Path, default=DEFAULT_PROFILES, help="居民初始属性 JSON")
    parser.add_argument("--load", type=Path, help="从 JSON 存档继续，创建一份新的日志")
    sampling = parser.add_mutually_exclusive_group()
    sampling.add_argument("--sample", action="store_true", help="为本局随机生成并记录行动种子")
    sampling.add_argument("--decision-seed", type=int, help="以固定随机种子采样居民行动；默认贪心解码")
    parser.add_argument("--trace", action="store_true", help="在终端显示开发者视角的行动和观察日志")
    args = parser.parse_args()
    if bool(args.api_base) != bool(args.api_model):
        parser.error("--api-base 与 --api-model 必须一同提供")
    if args.advance < 0 or (args.advance and not (args.demo or args.command is not None)):
        parser.error("--advance 需要搭配 --demo 或 --command，并指定非负分钟数")

    if not args.load:
        print("第 1 天 · 13:05　市长办公室", flush=True)
        print("朱丽叶穿着防护服走过了山丘。机械部想知道她说过什么，农场在等你的答复。")
        print("你是市长。接下来两班，要让机械部、农场和上层 IT 愿意继续一起值班。")
        for name, (_, question) in RESIDENTS.items():
            if question:
                print(f"{name} → 市长　{question}", flush=True)
    try:
        if args.api_base:
            from bunker.agents.http_model import ChatEndpoint

            respond = ChatEndpoint(args.api_base, args.api_model, os.environ.get("SILO_API_KEY"))
            model_id, revision, backend = args.api_model, "由服务端管理", "HTTP 聊天接口"
            print(f"居民推理使用模型 API　{model_id}", flush=True)
        else:
            print(f"正在本机加载 {MODEL_ID.rsplit('/', 1)[-1]}…", flush=True)
            respond = load_responder()
            model_id, revision, backend = MODEL_ID, MODEL_REVISION, "MLX 本地推理"
    except Exception as error:
        print(f"模型初始化失败：{error}\n请查看 README 的安装步骤。", file=sys.stderr)
        return 1

    args.log_dir.mkdir(parents=True, exist_ok=True)
    path = args.log_dir / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{os.getpid()}.jsonl"
    print(f"日志　{path.resolve()}", flush=True)
    with path.open("x", encoding="utf-8") as log:
        try:
            game = Game(respond, log, args.residents, args.trace, free_contact=True, work_accounts=True, personal_plans=True, receipt_followup=True, receipt_copy=True)
            if args.load:
                restore(game, args.load)
            if args.receipt_copy is not None:
                if game.receipt.offered and args.receipt_copy != game.receipt.copy:
                    raise ValueError("副本已供翻阅，不能回改留存方式。")
                game.receipt.copy = args.receipt_copy
            if args.free_contact is not None:
                game.contact.enabled = args.free_contact
            if args.duty_site:
                if game.pump.opened >= 0 and game.pump.department != args.duty_site:
                    raise ValueError("巡检单已发出，不能更换本班部门。")
                game.pump.department = args.duty_site
            if args.sample:
                game.decision_seed = secrets.randbits(32)
            elif args.decision_seed is not None:
                game.decision_seed = args.decision_seed
        except (OSError, ValueError) as error:
            print(f"无法加载游戏：{error}", file=sys.stderr)
            return 2
        game.record_start(
            model_id, revision, backend=backend, resumed_from=args.load.resolve() if args.load else None
        )
        if game.decision_seed is not None:
            print(f"行动种子　{game.decision_seed}")
        if args.load:
            print(f"{game.clock()}　已回到市长办公室。输入“收件箱”查看往来。")
            if game.reports:
                show_reports(game)
            else:
                latest = next((m for m in reversed(game.mayor_mail) if m["to"] == "市长"), None)
                if latest:
                    print(f"最近一封来信　{latest['from']} → 市长　{latest['text']}")
        if args.demo or args.command is not None:
            try:
                replies = game.turn(EXAMPLE if args.demo else args.command)
            except ValueError as error:
                print(error, file=sys.stderr)
                return 2
            show_replies(replies, game.clock(-1))
            for _ in range(args.advance):
                game.wait()
            show_reports(game)
            return int(any(answer is None for answer in replies.values()))
        play(game, save_path=path.with_suffix(".save.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
