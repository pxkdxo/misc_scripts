#!/usr/bin/env bash
# Play a slideshow of images in the terminal.

if [[ -n ${DEBUG+x} ]]; then
  set "-${DEBUGOPTS:-xv}"
fi

usage() {
  printf 'usage: %s [-h] [-d seconds] [image|directory ...]\n' "${0##*/}"
}

delay=7
while getopts ':hd:' opt; do
  case $opt in
    h) usage; exit 0 ;;
    d) delay=$OPTARG ;;
    *) usage >&2; exit 2 ;;
  esac
done
shift "$((OPTIND - 1))"
if ! [[ $delay =~ ^[0-9]+(\.[0-9]+)?$ ]]; then
  usage >&2
  exit 2
fi
if ! command -v catimg >/dev/null; then
  printf '%s: catimg: command not found\n' "${0##*/}" >&2
  exit 127
fi

files=()
shopt -s nullglob
collect() {
  local item
  for item in "$@"; do
    if [[ -d $item && ! -L $item ]]; then
      collect "$item"/*
    elif [[ -f $item ]]; then
      files+=("$item")
    else
      printf '%s: skipping %s\n' "${0##*/}" "$item" >&2
    fi
  done
}
if (( $# == 0 )); then
  set -- .
fi
collect "$@"
if (( ${#files[@]} == 0 )); then
  printf '%s: no images found\n' "${0##*/}" >&2
  exit 1
fi

trap 'exit 130' INT
trap 'exit 143' TERM
while :; do
  played=false
  for file in "${files[@]}"; do
    # Keep paths beginning with a dash from being interpreted as options.
    [[ $file == -* ]] && file="./$file"
    if catimg "$file"; then
      played=true
      sleep "$delay" || exit
    fi
  done
  $played || exit 1
done
