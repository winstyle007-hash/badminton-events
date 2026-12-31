
#!/usr/bin/env python3
"""每日自動抓全台國小羽球賽事 -> events.json (只用標準函式庫, GitHub Actions 直接跑)"""
import urllib.request, urllib.parse, xml.etree.ElementTree as ET, re, json, hashlib
from datetime import date, timedelta, datetime, timezone
from pathlib import Path

QUERIES=["國小羽球錦標賽 報名","全國國小盃羽球","國小羽球 簡章 報名截止","羽球錦標賽 國小組",
"台南 羽球錦標賽 國小","高雄 羽球錦標賽 國小","嘉義 羽球錦標賽 國小","屏東 羽球錦標賽 國小",
"雲林 羽球錦標賽 國小","台中 羽球錦標賽 國小","台北 羽球錦標賽 國小","桃園 羽球錦標賽 國小"]
# 想加官方站: 把公告列表頁 RSS/網址加進 sources.json 的 rss 陣列即可, 不用改程式
CITIES=["台南","臺南","高雄","嘉義","屏東","雲林","彰化","南投","台中","臺中","苗栗","新竹","桃園","新北","台北","臺北","基隆","台東","臺東","宜蘭","花蓮","澎湖","金門","馬祖"]
NORM={"臺南":"台南","臺中":"台中","臺北":"台北","臺東":"台東"}
MUST=["國小","國小盃","少年羽球","學童","低年級","中年級","高年級","中小學"]
BAD=["營隊","招生","徵才","夏令營","冬令營","體驗營","課程","教練培訓","裁判講習",
# 新聞稿排除: 已打完的賽果/慶賀類
"奪冠","冠軍出爐","摘金","封王","封后","捷報","狂賀","恭喜","逆轉","力克","擊敗","不敵","落敗",
"決賽","四強","晉級","淘汰","賽果","成績","名單出爐","頒獎","閉幕","落幕","圓滿","傳佳績","勇奪",
"衛冕","二連霸","首奪","登頂","稱霸","奪金","奪銀","奪銅","金牌","銀牌","銅牌","讓二追三","直落二","直落三"]
# 必須有報名/簡章訊號才收 (公告類), 純新聞沒有這些詞
SIGNUP=["報名","簡章","規程","競賽規程","開放報名","即日起","截止","邀請賽","公開賽","錦標賽","盃","排名賽","選拔賽"]
def fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 badminton-events-bot"})
    with urllib.request.urlopen(req,timeout=25) as r: return r.read()
def clean(s): return re.sub(r"<[^>]+>","",s or "").replace("&nbsp;"," ").strip()
def parse_dates(text):
    out=[]
    for y,m,d in re.findall(r"(20\d{2})[/年\-](\d{1,2})[/月\-](\d{1,2})",text):
        try: out.append(date(int(y),int(m),int(d)))
        except: pass
    for y,m,d in re.findall(r"(?<!\d)(11[0-9]|12[0-9])年(\d{1,2})月(\d{1,2})日",text):  # 民國年
        try: out.append(date(int(y)+1911,int(m),int(d)))
        except: pass
    return sorted(set(out))
def city_of(text):
    for c in CITIES:
        if c in text: return NORM.get(c,c)
    return "全國"
def deadline_of(text,dates):
    m=re.search(r"(報名[^。]{0,30}?(?:截止|至|止))",text)
    if m:
        ds=parse_dates(text[m.start():m.start()+80])
        if ds: return ds[-1]
    return None
def main():
    root=Path(__file__).resolve().parent.parent
    old=[]
    p=root/"events.json"
    if p.exists():
        try: old=[e for e in json.loads(p.read_text("utf-8")).get("events",[]) if e.get("keep")]
        except: pass
    sources=[]
    sp=root/"crawler"/"sources.json"
    if sp.exists():
        try: sources=json.loads(sp.read_text("utf-8")).get("rss",[])
        except: pass
    urls=[f"https://news.google.com/rss/search?q={urllib.parse.quote(q+' when:180d')}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant" for q in QUERIES]+sources
    found={}
    for url in urls:
        try: data=fetch(url)
        except Exception as e: print("skip",url,e); continue
        try: items=ET.fromstring(data).iter("item")
        except Exception as e: print("parse fail",e); continue
        for it in items:
            title=clean(it.findtext("title")); link=clean(it.findtext("link")); desc=clean(it.findtext("description"))
            text=title+" "+desc
            if "羽球" not in text or not any(k in text for k in MUST): continue
            if any(k in title for k in BAD): continue
            if not any(k in text for k in SIGNUP): continue
            # 標題要有賽事名詞, 避免一般羽球新聞
            if not re.search(r"(盃|錦標賽|公開賽|邀請賽|排名賽|選拔賽|聯賽)",title): continue
            title=re.sub(r"\s*-\s*[^-]{2,20}$","",title)  # 去掉新聞來源尾巴
            key=hashlib.md5(re.sub(r"\W","",title).encode()).hexdigest()
            dates=parse_dates(text); dl=deadline_of(text,dates)
            future=[d for d in dates if d>=date.today()-timedelta(days=14)]
            start=future[0] if future else None
            if dates and not future: continue  # 已結束自動下架
            found[key]={"city":city_of(text),"name":title,
              "dateStart":start.isoformat() if start else "9999-12-31",
              "dateText":start.strftime("%Y/%m/%d")+" 起（詳見簡章）" if start else "日期見簡章",
              "deadline":dl.isoformat() if dl else "9999-12-31",
              "fee":"見簡章","venue":"見簡章","info":desc[:120] or "自動抓取之公開公告，組別與規程以簡章為準。",
              "url":link,"source":"自動抓取"}
    events=old+list(found.values())
    # 去重: 同名保留 keep/較早日期
    uniq={}
    for e in events:
        k=re.sub(r"\W","",e["name"])
        if k not in uniq or e.get("keep"): uniq[k]=e
    events=sorted(uniq.values(),key=lambda e:e["dateStart"])
    out={"updatedAt":datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="minutes"),"events":events}
    p.write_text(json.dumps(out,ensure_ascii=False,indent=2),"utf-8")
    print(f"events: {len(events)}")
if __name__=="__main__": main()
