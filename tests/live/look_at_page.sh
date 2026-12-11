#!/usr/bin/env bash
# Open a built page in headless Chrome, type each given text, press its button, and print what the page then shows.
# Open a page a run built in a browser with no window, type each given text into its first field,
# press its button, and print the end of what the page then shows. It changes nothing: it works on
# a copy. For looking at a product after it was accepted, which no check of the system does.
#
#     tests/live/look_at_page.sh PRODUCT_DIRECTORY "a text to type" ["another" ...]
#
# It needs `google-chrome` on the path. The page's own requests go where the page sends them.
set -eu
src="$1"; shift
work="$(mktemp -d)"; cp -r "$src"/. "$work"/
cat >> "$work/index.html" <<'JS'
<script>
window.addEventListener('load', function () {
  var input = document.querySelector('input');
  input.value = decodeURIComponent(location.hash.slice(1));
  input.dispatchEvent(new Event('input', {bubbles: true}));
  var form = document.querySelector('form');
  var button = document.querySelector('button');
  if (form && form.requestSubmit) { form.requestSubmit(); } else if (button) { button.click(); }
});
</script>
JS
for text in "$@"; do
  hash="$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$text")"
  echo "=== typed: $text"
  timeout 90 google-chrome --headless=new --disable-gpu --virtual-time-budget=15000 --dump-dom "file://$work/index.html#$hash" 2>/dev/null | python3 -c "
import sys, re, html
dom = sys.stdin.read()
body = dom.split('<body', 1)[-1]
body = re.sub(r'<script.*?</script>', '', body, flags=re.S)
body = re.sub(r'<style.*?</style>', '', body, flags=re.S)
text = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', body)).split())
print(text[-330:])"
done
rm -rf "$work"
