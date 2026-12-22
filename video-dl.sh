#!/usr/bin/env bash
# Download one URL per input line with yt-dlp or youtube-dl.
# YTDL_IN: input fd (default 0); YTDL_OUT: output fd (default 2).
# YTDL_LOG: optional log file, relative to the destination or absolute.

usage() {
  printf 'usage: %s [downloader-options] destination\n' "${0##*/}"
}
error() {
  printf '%s: %s\n' "${0##*/}" "$*" >&2
}

if (( $# == 1 )) && [[ $1 == -h || $1 == --help ]]; then
  usage
  exit 0
fi
if (( $# == 0 )); then
  usage >&2
  exit 2
fi
if command -v yt-dlp >/dev/null; then
  downloader=yt-dlp
elif command -v youtube-dl >/dev/null; then
  downloader=youtube-dl
else
  error 'yt-dlp or youtube-dl is required'
  exit 127
fi

destination=${!#}
options=("${@:1:$(($# - 1))}")
case $destination in
  '') error 'destination must not be empty'; exit 1 ;;
  /*) ;;
  *) destination=./$destination ;;
esac
mkdir -p -- "$destination" && cd -P -- "$destination" || exit 1
printf '*> Destination set to %q\n' "$PWD"

input=${YTDL_IN:-0}
output=${YTDL_OUT:-2}
if ! [[ $input =~ ^[0-9]+$ && $output =~ ^[0-9]+$ ]]; then
  error 'YTDL_IN and YTDL_OUT must be file descriptors'
  exit 2
fi
if ! { : <&"$input"; } 2>/dev/null || ! { : >&"$output"; } 2>/dev/null; then
  error 'invalid file descriptor'
  exit 1
fi

log=${YTDL_LOG:-}
if [[ -n $log ]]; then
  mkdir -p -- "$(dirname -- "$log")" && : >> "$log" || exit 1
fi
log_event() {
  if [[ -n $log ]]; then
    printf '%s: [%04d] %s %s\n' "$(date '+%F %T')" "$number" "$1" "$url" >> "$log"
  fi
}

trap 'exit 130' INT
trap 'exit 143' TERM
status=0
number=0
while IFS= read -r -u "$input" url || [[ -n $url ]]; do
  [[ -n $url ]] || continue
  number=$((number + 1))
  log_event Starting || status=1
  if "$downloader" "${options[@]}" -- "$url" </dev/null >&"$output" 2>&1; then
    log_event Success || status=1
  else
    status=1
    log_event Failure
  fi
done
exit "$status"
