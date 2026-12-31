
#!/usr/bin/env python3
"""主來源: MY Livescore賽事頁 / 中華羽協 ; 輔助搜尋最多9筆 -> events.json"""
import urllib.request,urllib.parse,xml.etree.ElementTree as ET,re,json,ssl
from html.parser import HTMLParser
from datetime import date,timedelta,datetime,timezone
from pathlib import Path
PRIMARY=[("MY Livescore","https://mylivescore.tw/matches.html"),
 ("中華民國羽球協會","https://www.ctb.org.tw/information.asp?id=227")]
QUERIES=["國小羽球錦標賽 報名 簡章","全國國小盃羽球 報名","台南 高雄 羽球錦標賽 國小 報名"]
CITIES=["台南","臺南","高雄","嘉義","屏東","雲林","彰化","南投","台中","臺中","苗栗","新竹","桃園","新北","台北","臺北","基隆","台東","臺東","宜蘭","花蓮","澎湖","金門","馬祖"]
NORM={"臺南":"台南","臺中":"台中","臺北":"台北","臺東":"台東"}
MUST=["國小","國小盃","少年","青少年","學童","低年級","中年級","高年級","中小學","分齡","U9","U11","U13","未來之星"]
INTL=["SUPER","馬來西亞","印度","印尼","德國","全英","瑞士","法國","日本公開","韓國公開","中國公開","香港公開","泰國公開","亞洲羽球","世界巡迴","丹麥","加拿大公開","澳洲公開","西班牙","荷蘭","捷克","亞洲團體","湯姆斯","優霸","蘇迪曼","BWF","世界羽球","奧運"]
BAD=["營隊","招生","徵才","夏令營","冬令營","課程","講習","奪冠","摘金","封王","捷報","狂賀","恭喜","逆轉","決賽","晉級","賽果","頒獎","閉幕","落幕","衛冕","金牌","銀牌","銅牌","成績公告","秩序冊","賽程表","抽籤"]
EVENT=re.compile(r"(盃|錦標賽|公開賽|邀請賽|排名賽|選拔賽|聯賽|分齡賽)")
CTX=ssl._create_unverified_context()
HDR={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36","Accept-Language":"zh-TW,zh;q=0.9"}
def _get(url):
    req=urllib.request.Request(url,headers=HDR)
    with urllib.request.urlopen(req,timeout=25,context=CTX) as r:
        return r.read().decode(r.headers.get_content_charset() or "utf-8","ignore")
_pw=None;_browser=None
def fetch_browser(url):
    global _pw,_browser
    from playwright.sync_api import sync_playwright
    if _browser is None:
        _pw=sync_playwright().start()
        args=["--disable-blink-features=AutomationControlled"]
        try:_browser=_pw.chromium.launch(channel="msedge",headless=False,args=args)
        except Exception:_browser=_pw.chromium.launch(headless=False,args=args)
    pg=_browser.new_page(locale="zh-TW")
    try:
        pg.goto(url,timeout=45000,wait_until="domcontentloaded")
        for _ in range(15):  # 等 Cloudflare 驗證通過, 最多30秒
            pg.wait_for_timeout(2000)
            if "安全驗證" not in pg.content() and "Just a moment" not in pg.content():break
        pg.wait_for_timeout(3000)
        if "matches.html" in url:  # 點篩選: 報名中 + 羽球
            for label in ("報名中","羽球"):
                try:
                    pg.get_by_text(label,exact=True).first.click(timeout=5000)
                    pg.wait_for_timeout(3000)
                except Exception as e:print("click fail",label,e,flush=True)
            pg.wait_for_timeout(3000)
        return pg.content()
    finally:pg.close()
def fetch(url):
    host=urllib.parse.urlparse(url).hostname or ""
    if host.endswith("mylivescore.tw"):
        try:return fetch_browser(url)
        except Exception as e:print("browser fail",url,e,flush=True)
    return _get(url)
def clean(s):
    s=re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>"," ",s or "",flags=re.S|re.I)
    s=re.sub(r"\{\"@context\".*"," ",s,flags=re.S)
    return re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",s)).strip()
class Links(HTMLParser):
    def __init__(self):super().__init__();self.out=[];self.href=None;self.buf=[]
    def handle_starttag(self,t,a):
        if t=="a":self.href=dict(a).get("href");self.buf=[]
    def handle_data(self,d):
        if self.href is not None:self.buf.append(d)
    def handle_endtag(self,t):
        if t=="a" and self.href:self.out.append((self.href,clean(" ".join(self.buf))));self.href=None
def parse_dates(text):
    out=[]
    for y,m,d in re.findall(r"(20\d{2})[/年\-](\d{1,2})[/月\-](\d{1,2})",text):
        try:out.append(date(int(y),int(m),int(d)))
        except:pass
    for y,m,d in re.findall(r"(?<!\d)(11[0-9]|12[0-9])年(\d{1,2})月(\d{1,2})日",text):
        try:out.append(date(int(y)+1911,int(m),int(d)))
        except:pass
    return sorted(set(out))
def city_of(text):
    for c in CITIES:
        if c in text:return NORM.get(c,c)
    return "全國"
def info_of(desc,source):
    for kw in ("比賽日期","競賽日期","比賽地點","報名日期","組別"):
        i=desc.find(kw)
        if i>=0:return desc[i:i+140]
    return desc[:140] or f"來源：{source}，組別與規程以簡章為準。"
def make(name,url,desc,source):
    text=name+" "+desc
    dates=[d for d in parse_dates(text) if d>=date.today()-timedelta(days=14)]
    if parse_dates(text) and not dates:return None
    start=dates[0] if dates else None;dl=None
    m=re.search(r"報名",text)
    if m:
        ds=parse_dates(text[m.start():m.start()+90])
        if ds:dl=ds[-1]
    return {"city":city_of(text),"name":name[:80],"dateStart":start.isoformat() if start else "9999-12-31",
     "dateText":start.strftime("%Y/%m/%d")+" 起（詳見簡章）" if start else "日期見簡章",
     "deadline":dl.isoformat() if dl else "9999-12-31","fee":"見簡章","venue":"見簡章",
     "info":info_of(desc,source),"url":url,"source":source}
def primary():
    found={}
    for source,base in PRIMARY:
        try:html=fetch(base)
        except Exception as e:print("primary skip",base,e,flush=True);continue
        p=Links()
        try:p.feed(html)
        except:continue
        for t,u in re.findall(r"\[([^\]]{6,80})\]\((https?://[^)\s]+)\)",html):
            if EVENT.search(t):p.out.append((u,clean(t)))
        if source in ("MY Livescore","中華民國羽球協會"):
            txt=clean(html);print("DEBUG",source,"text",txt[:600],flush=True)
            for t in re.findall(r"([^\s，。|]{4,40}?(?:盃|錦標賽|公開賽|邀請賽|分齡賽))",txt):
                if len(t)>=6:p.out.append((base,t))
        cand=[t for h,t in p.out if len(t)>=6 and EVENT.search(t)]
        print("DEBUG",source,"links",len(p.out),"event-like",len(cand),"sample",cand[:8],flush=True)
        for href,title in p.out:
            if len(title)<6 or not EVENT.search(title):continue
            if any(k in title for k in BAD):continue
            if any(k in title for k in INTL) and "國小" not in title:continue
            ym=re.search(r"(20\d{2})",title)
            if ym and int(ym.group(1))<date.today().year:continue
            if "歷屆" in title:continue
            url=urllib.parse.urljoin(base,href)
            if urllib.parse.urlparse(url).path in ("","/"):continue
            desc=""
            try:desc=clean(fetch(url))[:15000]
            except Exception as e:print("detail skip",url,e,flush=True)
            if not any(k in title+desc for k in MUST):continue
            e=make(title,url,desc,source)
            if e:found[re.sub(r"\W","",title)]=e
        print(source,base,"cumulative",len(found),flush=True)
    return found
def supplement(limit=9):
    found={}
    for q in QUERIES:
        url=f"https://www.bing.com/search?format=rss&q={urllib.parse.quote(q)}"
        try:items=ET.fromstring(fetch(url).encode()).iter("item")
        except Exception as e:print("news skip",e,flush=True);continue
        for it in items:
            if len(found)>=limit:return found
            title=re.sub(r"\s*-\s*[^-]{2,20}$","",clean(it.findtext("title")))
            desc=clean(it.findtext("description"));link=clean(it.findtext("link"))
            if "羽球" not in title+desc or not EVENT.search(title):continue
            if any(k in title for k in BAD):continue
            if not any(k in title+desc for k in ["國小","少年","學童","低年級","中年級","高年級"]):continue
            if not any(k in title+desc for k in ["報名","簡章","規程","截止"]):continue
            e=make(title,link,desc,"輔助搜尋")
            if e:found[re.sub(r"\W","",title)]=e
    return found
def enrich(events):
    for e in events:
        if e["dateStart"]!="9999-12-31":continue
        q=urllib.parse.quote(e["name"]+" 羽球 比賽日期");text=""
        for u in (f"https://www.bing.com/search?format=rss&q={q}",f"https://news.google.com/rss/search?q={q}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"):
            try:text+=clean(fetch(u))+" "
            except Exception as ex:print("enrich skip",e["name"],ex,flush=True)
        ds=[d for d in parse_dates(text) if d>=date.today()-timedelta(days=14)]
        ym=re.search(r"(20\d{2})",e["name"])
        if ym:ds=[d for d in ds if d.year==int(ym.group(1))] or ds
        if ds:
            e["dateStart"]=ds[0].isoformat();e["dateText"]=ds[0].strftime("%Y/%m/%d")+" 起（搜尋摘要，詳見簡章）"
            print("enrich date",e["name"],e["dateStart"],flush=True)
        if e["city"]=="全國":e["city"]=city_of(text)
def main():
    root=Path(__file__).resolve().parent.parent;p=root/"events.json";old=[]
    if p.exists():
        try:old=[e for e in json.loads(p.read_text("utf-8")).get("events",[]) if e.get("keep")]
        except:pass
    main_src=primary();print("primary:",len(main_src),flush=True)
    supp=supplement(9);print("supplement:",len(supp),flush=True)
    uniq={}
    for e in old+list(supp.values())+list(main_src.values()):uniq[re.sub(r"\W","",e["name"])]=e
    events=sorted(uniq.values(),key=lambda e:e["dateStart"]);enrich(events)
    events=sorted(events,key=lambda e:e["dateStart"])
    p.write_text(json.dumps({"updatedAt":datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="minutes"),"events":events},ensure_ascii=False,indent=2),"utf-8")
    print("events:",len(events),flush=True)
if __name__=="__main__":main()
