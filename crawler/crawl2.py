#!/usr/bin/env python3
"""主來源: MY Livescore賽事頁 / 中華羽協資訊頁 ; 輔助搜尋最多9筆 -> events.json"""
import os,urllib.request,urllib.parse,xml.etree.ElementTree as ET,re,json,ssl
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
    url=urllib.parse.quote(url,safe=":/?&=#%")
    req=urllib.request.Request(url,headers=HDR)
    last=None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req,timeout=60,context=CTX) as r:
                return r.read().decode(r.headers.get_content_charset() or "utf-8","ignore")
        except Exception as e:
            last=e;print("fetch retry",attempt+1,url,e,flush=True)
    raise last
_pw=None;_browser=None
def fetch_browser(url):
    global _pw,_browser
    from playwright.sync_api import sync_playwright
    if _browser is None:
        _pw=sync_playwright().start();args=["--disable-blink-features=AutomationControlled"]
        try:_browser=_pw.chromium.launch(channel="msedge",headless=False,args=args)
        except Exception:_browser=_pw.chromium.launch(headless=False,args=args)
    pg=_browser.new_page(locale="zh-TW")
    try:
        pg.goto(url,timeout=45000,wait_until="domcontentloaded")
        for _ in range(15):
            pg.wait_for_timeout(2000)
            if "安全驗證" not in pg.content() and "Just a moment" not in pg.content():break
        pg.wait_for_timeout(3000)
        if "matches.html" in url:
            try:pg.get_by_text("報名中",exact=True).first.click(timeout=5000);pg.wait_for_timeout(2000)
            except Exception as e:print("click fail 報名中",e,flush=True)
            def set_select(text):
                return pg.evaluate("""(t)=>{for(const s of document.querySelectorAll('select')){for(const o of s.options){if(o.text.trim()===t){s.value=o.value;s.dispatchEvent(new Event('change',{bubbles:true}));return true}}}return false}""",text)
            print("select 羽球",set_select("羽球"),flush=True);pg.wait_for_timeout(3000)
            html="";signup_urls=[];info_urls=[]
            for yr in ("2027年","2026年"):
                if not set_select(yr):continue
                pg.wait_for_timeout(3000);html+=pg.content();print("select year",yr,flush=True)
                for label,store in (("我要報名",signup_urls),("賽事連結",info_urls)):
                 btns=pg.get_by_text(label,exact=True)
                 n=btns.count();print("DEBUG MY buttons",label,yr,n,flush=True)
                 for i in range(n):
                    url=""
                    try:
                        btn=pg.get_by_text(label,exact=True).nth(i)
                        try:
                            with pg.context.expect_page(timeout=6000) as pop:
                                btn.click(timeout=5000)
                            page=pop.value;page.wait_for_timeout(2500);url=page.url;page.close()
                        except Exception:
                            pg.wait_for_timeout(2500)
                            if "matches.html" not in pg.url:
                                url=pg.url;pg.go_back();pg.wait_for_timeout(2500)
                    except Exception as e:print("signup click fail",yr,i,e,flush=True)
                    store.append(url);print("DEBUG MY",label,"url",yr,i,url,flush=True)
            return html+"\n<!--SIGNUPURLS:"+json.dumps(signup_urls)+"--><!--INFOURLS:"+json.dumps(info_urls)+"-->"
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
PLACE={"永康":"台南","鳳山":"高雄","中壢":"桃園","板橋":"新北","新莊":"新北","三重":"新北","豐原":"台中","員林":"彰化","斗六":"雲林","竹北":"新竹","頭份":"苗栗","羅東":"宜蘭","玉里":"花蓮","關山":"台東"}
def city_of(text):
    for k,v in PLACE.items():
        if k in text:return v
    hits=[(text.find(c),c) for c in CITIES if c in text]
    return NORM.get(min(hits)[1],min(hits)[1]) if hits else "全國"
def info_of(desc,source):
    for kw in ("比賽日期","競賽日期","比賽地點","報名日期","組別"):
        i=desc.find(kw)
        if i>=0:return desc[i:i+140]
    return desc[:140] or f"來源：{source}，組別與規程以簡章為準。"
def grab(text,kws,stop=60):
    for kw in kws:
        i=text.find(kw)
        if i>=0:
            seg=text[i+len(kw):i+len(kw)+stop].strip(" ：:，,")
            seg=re.split(r"(比賽|報名|主辦|承辦|組別|費用|地點|日期|賽制|獎勵|注意事項)",seg)[0].strip(" ：:，,。")
            if 2<len(seg)<=stop:return seg
    return ""
def venue_of(t):
    v=grab(t,["比賽地點","競賽地點","比賽場地","活動地點","地點"],50)
    if v and any(k in v for k in ["館","場","中心","學校","國小","國中","大學","體育"]):
        return re.sub(r"(男子組|女子組|男單|女單|國小組|公開組).*$","",v)
    m=re.search(r"([\u4e00-\u9fff]{2,20}(?:體育館|羽球館|活動中心|體育場))",t)
    if m:return re.sub(r"(男子組|女子組|男單|女單|國小組|公開組).*$","",m.group(1))
    m=re.search(r"賽事連結\s+\S+\s+(\S{2,30})\s+20\d{2}-",t)
    return m.group(1) if m else "見簡章"
def fee_of(t):
    parts=[]
    for label in ["單打","雙打","團體","每人","每隊","報名費"]:
        m=re.search(label+r"[^0-9]{0,12}?(\d{3,5})\s*元",t)
        if m:parts.append(f"{label} {m.group(1)}元")
    if parts:return "、".join(dict.fromkeys(parts))
    m=re.search(r"(\d{3,5})\s*元",t);return m.group(1)+"元" if m else "見簡章"
def groups_of(t):
    g=[k for k in ["低年級","中年級","高年級","一二年級","三四年級","五六年級","國小組","少年組","U9","U11","U13","男單","女單","男雙","女雙","混雙","團體賽","團體組"] if k in t]
    return "、".join(g) if g else "見簡章"
def grades_of(t):
    gr=set()
    if any(k in t for k in ["低年級","一二年級","U9"]):gr|={1,2}
    if any(k in t for k in ["中年級","三四年級","U11"]):gr|={3,4}
    if any(k in t for k in ["高年級","五六年級","U13"]):gr|={5,6}
    mp={"一":1,"二":2,"三":3,"四":4,"五":5,"六":6}
    m=re.search(r"國小([一二三四五六])至([一二三四五六])年級",t)
    if m:gr|=set(range(mp[m.group(1)],mp[m.group(2)]+1))
    if not gr and "國小" in t:gr={1,2,3,4,5,6}
    return sorted(gr)
def format_of(t):
    f=[k for k in ["淘汰賽","循環賽","21分","15分","11分","三局兩勝","一局"] if k in t]
    return "、".join(f) if f else "見簡章"
def make(name,url,desc,source,pdf=""):
    text=name+" "+desc
    dates=[d for d in parse_dates(text) if d>=date.today()-timedelta(days=14)]
    if parse_dates(text) and not dates:return None
    start=dates[0] if dates else None;dl=None
    m=re.search(r"報名",text)
    if m:
        ds=parse_dates(text[m.start():m.start()+90])
        if ds:dl=ds[-1]
    return {"city":city_of(text),"name":name[:80],"dateStart":start.isoformat() if start else "9999-12-31",
     "dateText":(start.strftime("%Y/%m/%d")+(" - "+dates[-1].strftime("%Y/%m/%d") if len(dates)>1 and (dates[-1]-start).days<=14 else " 起")+"（詳見簡章）") if start else "日期見簡章",
     "deadline":dl.isoformat() if dl else "9999-12-31","fee":fee_of(text),"venue":venue_of(text),
     "groups":groups_of(text),"grades":grades_of(text),"organizer":grab(text,["主辦單位","主辦"],30) or "見簡章",
     "format":format_of(text),"pdfUrl":pdf,
     "status":"已截止" if dl and dl<date.today() else ("即將截止" if dl and (dl-date.today()).days<=7 else "報名中"),
     "info":info_of(desc,source),"url":url,"source":source}

def pdf_text(url):
    url=urllib.parse.quote(url,safe=":/?&=#%")
    req=urllib.request.Request(url,headers=HDR)
    with urllib.request.urlopen(req,timeout=40,context=CTX) as r:data=r.read()
    import sys
    vendor=str(Path(__file__).resolve().parent/"vendor")
    if vendor not in sys.path:sys.path.insert(0,vendor)
    try:
        from pypdf import PdfReader
    except ImportError:
        import subprocess
        subprocess.check_call([sys.executable,"-m","pip","install","-q","--target",vendor,"pypdf"])
        from pypdf import PdfReader
    import io
    reader=PdfReader(io.BytesIO(data))
    return clean(" ".join((pg.extract_text() or "") for pg in reader.pages[:10]))
FAILED_SOURCES=set()
def primary():
    found={}
    for source,base in PRIMARY:
        try:html=fetch(base)
        except Exception as e:print("primary skip",base,e,flush=True);FAILED_SOURCES.add(source);continue
        p=Links()
        try:p.feed(html)
        except:continue
        txt=clean(html);print("DEBUG",source,"text",txt[:600],flush=True)
        urls=sorted(set(re.findall(r'(?:href|onclick|data-[a-z-]+)=["\']([^"\']{3,120})',html)))
        print("DEBUG",source,"url-patterns",[u for u in urls if any(k in u for k in ("match","event","detail","id=",".html",".asp"))][:20],flush=True)
        print("DEBUG",source,"link-titles",[(h[:60],t[:30]) for h,t in p.out if t][:25],flush=True)
        if source=="MY Livescore":
            m=re.search(r"<!--SIGNUPURLS:(.*?)-->",html,re.S)
            signup=json.loads(m.group(1)) if m else []
            m=re.search(r"<!--INFOURLS:(.*?)-->",html,re.S)
            infourls=json.loads(m.group(1)) if m else []
            opids=list(dict.fromkeys(re.findall(r"opid[=\"':\s]+(\d{4,})",html)))
            print("DEBUG MY opids",opids[:20],flush=True)
            pat=re.compile(r"(臺北市|新北市|基隆市|桃園市|新竹市|新竹縣|苗栗縣|臺中市|彰化縣|南投縣|雲林縣|嘉義市|嘉義縣|臺南市|高雄市|屏東縣|宜蘭縣|花蓮縣|臺東縣|澎湖縣|金門縣|連江縣)\s+羽球\s+(.+?)\s+我要報名")
            for i,(city,title) in enumerate(pat.findall(txt)):
                title=title.strip()
                if any(k in title for k in BAD+INTL):continue
                url=(signup[i] if i<len(signup) and signup[i] else
                     f"https://go.mylivescore.link/?opid={opids[i]}&openExternalBrowser=1" if i<len(opids) else base)
                desc=city+" "+title
                detail_url=infourls[i] if i<len(infourls) and infourls[i] else url
                if detail_url and "matches.html" not in detail_url:
                    try:
                        raw=fetch(detail_url);desc=city+" "+title+" "+clean(raw)[:15000]
                        ct=clean(raw);print("DEBUG MY detail",title[:20],ct[:200],flush=True)
                        print("DEBUG MY detail2",title[:20],ct[200:700],flush=True)
                        if url and url!=detail_url:
                            try:
                                st=clean(fetch(url))
                                for kw in ("截止","報名期間","報名日期","報名時間"):
                                    i=st.find(kw)
                                    if i>=0:print("DEBUG MY signup-seg",title[:20],st[max(0,i-40):i+100],flush=True);break
                                desc+=" "+st[:8000]
                            except Exception as ex:print("MY signup skip",ex,flush=True)
                    except Exception as ex:print("MY detail skip",title[:20],ex,flush=True)
                e=make(title,url,desc,source)
                if e:e["city"]=NORM.get(city[:2],city[:2]);found[re.sub(r"\W","",title)]=e
            print("DEBUG MY text-events",len(found),flush=True)
        if source=="中華民國羽球協會":
            rows=re.findall(r"<tr[^>]*>(.*?)</tr>",html,re.S|re.I)
            n=0
            for row in rows:
                rtxt=clean(row)
                m=re.search(r"((?:20\d{2}|1\d{2})[^&]{4,40}?(?:錦標賽|公開賽|分齡賽|聯賽))",rtxt)
                if not m:continue
                title=m.group(1).strip();n+=1
                hrefs=re.findall(r'href=["\']([^"\']+)',row)
                url=urllib.parse.urljoin(base,hrefs[-1]) if hrefs else base
                if any(k in title for k in BAD):continue
                if any(k in title for k in INTL) and "國小" not in title:continue
                ym=re.search(r"(20\d{2})",title)
                if ym and int(ym.group(1))<date.today().year:continue
                desc="";pdf=url if url.lower().endswith(".pdf") else ""
                if pdf:
                    try:
                        desc=pdf_text(url)[:15000]
                        print("DEBUG PDF text",title[:20],desc[:300],flush=True)
                    except Exception as e:print("pdf skip",url,e,flush=True)
                if not pdf:
                    try:desc=clean(fetch(url))[:15000]
                    except Exception as e:print("detail skip",url,e,flush=True)
                if not any(k in title+desc for k in MUST):continue
                e=make(title,url,desc,source,pdf)
                if e:found[re.sub(r"\W","",title)]=e;print("DEBUG CTB kept",title,url,flush=True)
            print("DEBUG CTB rows",n,flush=True)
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
            if url.rstrip("/")==base.rstrip("/"):continue
            desc="";pdf=url if url.lower().endswith(".pdf") else ""
            try:
                if pdf:desc=pdf_text(url)[:15000]
                else:
                    raw=fetch(url);desc=clean(raw)[:15000]
                    m=re.search(r'href=["\']([^"\']+\.pdf[^"\']*)',raw,re.I)
                    if m:pdf=urllib.parse.urljoin(url,m.group(1))
            except Exception as e:print("detail skip",url,e,flush=True)
            if not any(k in title+desc for k in MUST):continue
            e=make(title,url,desc,source,pdf)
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
def merge_fill(a,b):
    for k,v in b.items():
        if k in ("name","url"):continue
        if a.get(k) in (None,"","見簡章","9999-12-31","全國",[]) and v not in (None,"","見簡章","9999-12-31",[]):a[k]=v
    return a
def notify(new_events):
    if not new_events:return
    msg="🏸 新賽事公告\n"+"\n".join(f"・{e['name']}（{e['city']}，截止 {e['deadline']}）{e['url']}" for e in new_events)
    (Path(__file__).resolve().parent.parent/"changes.txt").write_text(msg,"utf-8");print(msg,flush=True)
    hook=os.environ.get("NOTIFY_WEBHOOK","")
    if hook:
        try:
            req=urllib.request.Request(hook,data=json.dumps({"text":msg}).encode(),headers={"Content-Type":"application/json"})
            urllib.request.urlopen(req,timeout=15)
        except Exception as e:print("notify fail",e,flush=True)
def main():
    root=Path(__file__).resolve().parent.parent;p=root/"events.json";old_all=[]
    if p.exists():
        try:old_all=json.loads(p.read_text("utf-8")).get("events",[])
        except:pass
    old_keep=[e for e in old_all if e.get("keep")]
    old_by={re.sub(r"\W","",e["name"]):e for e in old_all}
    main_src=primary();print("primary:",len(main_src),flush=True)
    supp=supplement(9);print("supplement:",len(supp),flush=True)
    if not main_src and not supp:
        print("WARNING 兩來源皆0筆, 保留舊資料不覆蓋",flush=True)
        (root/"changes.txt").write_text("⚠️ 本次抓取 0 筆，已保留舊資料，請檢查來源網站。","utf-8");return
    retained=[e for e in old_all if e.get("source") in FAILED_SOURCES]
    if retained:print("retain old from failed sources",FAILED_SOURCES,len(retained),flush=True)
    uniq={}
    for e in old_keep+retained+list(supp.values())+list(main_src.values()):
        k=re.sub(r"\W","",e["name"]);uniq[k]=merge_fill(uniq[k],e) if k in uniq else dict(e)
    today=date.today().isoformat();new_events=[]
    for k,e in uniq.items():
        prev=old_by.get(k);e["firstSeen"]=(prev or {}).get("firstSeen",today)
        e["isNew"]=prev is None and not e.get("keep")
        if e["isNew"]:new_events.append(e)
        e.setdefault("grades",grades_of(e["name"]+" "+e.get("info","")))
        for f in ("groups","organizer","format","pdfUrl","status"):e.setdefault(f,"見簡章" if f!="pdfUrl" else "")
    events=sorted(uniq.values(),key=lambda e:e["dateStart"]);enrich(events)
    for e in events:
        if e["deadline"]!="9999-12-31":
            dl=date.fromisoformat(e["deadline"])
            e["status"]="已截止" if dl<date.today() else ("即將截止" if (dl-date.today()).days<=7 else "報名中")
    active=[e for e in events if e["dateStart"]>=(date.today()-timedelta(days=3)).isoformat()]
    ended=[e for e in events if e not in active]
    active=sorted(active,key=lambda e:(e["deadline"],e["dateStart"]))
    p.write_text(json.dumps({"updatedAt":datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="minutes"),"events":active,"ended":ended[-30:]},ensure_ascii=False,indent=2),"utf-8")
    notify(new_events);print("events:",len(active),"ended:",len(ended),"new:",len(new_events),flush=True)
if __name__=="__main__":main()
