#!/bin/zsh
cd -- "${0:A:h}" || exit 4
for py in python3 /opt/homebrew/bin/python3 "$HOME"/.local/bin/python3.11 /usr/local/bin/python3; do
  if "$py" -I -B -c 'import sys;sys.exit(sys.version_info<(3,11))' 2>/dev/null; then
    break
  fi
  py=''
done
if [[ -z "$py" ]]; then
  print '需要 Python 3.11 或更高版本。'
  exit 4
fi
while true; do
  print
  print 'CINEKILN  铸镜    /    v0.1.0 本地版'
  print '1  洗衣店 · 删除字幕前后'
  print '2  洗衣店 · 改成一镜到底'
  print '3  双人争吵 · 谁让谁停下'
  print '4  无对白告别 · 决定与离开'
  print '5  逐行输入自己的戏（可另存场景单）'
  print 'q  退出'
  read "choice?请选择 > " || break
  case "$choice" in
    1) "$py" -B -m cinekiln direct examples/laundry/scene.txt --source examples/laundry/source.txt --timing examples/laundry/leak.json --after examples/laundry/fixed.json ;;
    2) "$py" -B -m cinekiln direct examples/laundry/scene.txt --one-take --previous examples/laundry/scene.txt ;;
    3) "$py" -B -m cinekiln direct examples/argument/scene.txt ;;
    4) "$py" -B -m cinekiln direct examples/farewell/scene.txt ;;
    5)
      print '要接着改稿，请填写作品目录里的新文件绝对路径。回车只预览。'
      read -r "sheet?场景单路径 > " || break
      if [[ -z "$sheet" ]]; then
        "$py" -B -m cinekiln ask
      elif [[ "$sheet" != /* || "${sheet:A}" == "$PWD"/* ]]; then
        print '请用仓库外的绝对路径，避免误提交剧本。'
      else
        "$py" -B -m cinekiln ask --save-scene "$sheet"
      fi ;;
    q|Q) break ;;
  esac
done
