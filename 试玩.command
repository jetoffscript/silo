#!/bin/zsh
cd -- "${0:A:h}" || exit 1
print '18 号地堡'
print '1　从第一天下午开始'
print '2　接手领班上报后的市长办公室'
print '3　从雪莉的视角回看上报局'
print '4　对照同一封私信，看领班的选择和实际投递'
print '5　接手次晨的三层协调申请'
print '6　接手机械部排班期限回签'
read 'choice?选择（回车从第一天开始）> '
if [[ "$choice" == 3 || "$choice" == 4 ]]; then
  if [[ "$choice" == 3 ]]; then
    python3 replay.py 'examples/领班来信/上报.jsonl' --as 雪莉 || exit $?
  else
    python3 replay.py 'examples/领班来信/私下回信.jsonl' --compare 'examples/领班来信/上报.jsonl' || exit $?
  fi
  if [[ -t 0 && -t 1 ]]; then
    read '?回车结束回放。'
  fi
  exit 0
fi
case "$choice" in
  6) args=(--load 'examples/排班期限/排班前.save.json') ;;
  5) args=(--load 'examples/两日交班/协调席.save.json') ;;
  1|'') args=(--sample) ;;
  2) args=(--load 'examples/领班来信/市长办公室.save.json') ;;
  *) print '请输入 1 至 6。'; exit 2 ;;
esac
if [[ ! -x .venv/bin/python ]]; then
  print '本地运行环境尚未安装，请参阅 README 的安装步骤。'
  exit 1
fi
exec .venv/bin/python silo.py "${args[@]}"
