"""Tells the search engines behind IndexNow (Bing, Yandex, Seznam and others) that pages of the
website changed. Run it after a deploy:

    python tools/indexnow.py            every page of site/sitemap.xml
    python tools/indexnow.py /news      only these

It sends nothing but the site's own public addresses. The key is public by design: the same text
sits on the site as /<key>.txt and proves that the sender runs the site. Google does not take part;
it reads the sitemap."""
import glob
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = "retro.dieergames.hu"


def main():
    keys = [k for k in (os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(ROOT, "site", "*.txt")))
            if re.match(r"^[0-9a-f]{32}$", k)]
    if len(keys) != 1:
        sys.exit("site/ must hold exactly one key file")
    with open(os.path.join(ROOT, "site", "sitemap.xml"), encoding="utf-8") as fh:
        urls = re.findall(r"<loc>([^<]+)</loc>", fh.read())
    if sys.argv[1:]:
        urls = ["https://%s%s" % (HOST, p) for p in sys.argv[1:]]
    body = json.dumps({"host": HOST, "key": keys[0], "urlList": urls}).encode("utf-8")
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "RetroCompanion"})
    with urllib.request.urlopen(req, timeout=30) as r:
        print("%d addresses sent, answer %d" % (len(urls), r.status))


if __name__ == "__main__":
    main()
