# PDF帳票の枠線座標化（検証記録）

2026-12-22 JST。東京都教育委員会の[教育職員免許状授与申請書（第1号様式・個人申請用）](https://www.kyoiku.metro.tokyo.lg.jp/documents/d/kyoiku/m_shinsei_11_r0404) 第1頁の枠線だけを抽出して比較した。公式申請書の複製や提出用帳票ではない。原本の文字、フォントファイル、PDFそのものは収録しない。

## 観測

- 原本 SHA-256: `f445f8123158b1045a057ceef4cc4a21278b1cf1c84676871bb4ffc1aec8a48b`。A4相当 595.32 × 842.04 pt、2ページ中1ページのみ。PDFにベクター図形が残っている。
- 353個の不透明な黒矩形を 341個に重複除去し、同じ帯の接続・重なりをまとめて113個へ。点線1本は別の線として保持。RLEや画素の全走査で座標を推定しない。
- X軸47点・Y軸46点を辞書化。矩形は両軸の端点番号で管理。0.01 pt刻みに量子化するためPDFの全バイト可逆ではない。矩形の未集約TOON 9,064 B→2,217 B（75.5%減、どちらもTOONの比較）。
- 共有座標で分割した2,256個の小領域のうち、黒矩形を除いた白い領域の連結成分は26個（外側1、内側25、内側の長方形22）。点線は閉じた境界として扱わない。白領域は入力項目の意味を確定するものではない。
- 文字列のフォント名・サイズは第1頁の抽出可能な95テキストspanすべてMS-Mincho（9 pt: 91 span、9.96 pt: 4 span）。同一フォントが端末にあるかは別条件（ここではMS-Mincho実フォントは利用不可）。本文・字形を含む再現率は未測定。

## BTK照合

原本PDFからpypdfで文字描画だけを除去（テキスト抽出結果が空かつ354図形を保持）したPDFを参照とし、TOONを読み戻して生成したSVGをMuPDFでPDFへ変換。同一PDF描画エンジンで両者を同じdpiでPNG化し、[BTK image_diff](https://github.com/myon-bioinformatics/BrowserTestKit/blob/e393139aa1aeb1d92b0cfea245bb4b3d8d9a6db6/docs/image-diff.md)の実関数で比較した。黒マスクは両方に同じ輝度128未満の条件を適用。IoU = 黒領域の交差/和集合。白い余白が多いため全ピクセル一致率だけでは評価しない。

| dpi | 黒領域IoU | 原本黒領域の再現率 | 出力黒領域の適合率 | 厳密RGBA差分 | RGB差16超 |
|---:|---:|---:|---:|---:|---:|
| 72 | 99.55% | 99.95% | 99.60% | 14,718/502,428 | 276 |
| 144 | 99.31% | 99.99% | 99.32% | 23,699/2,006,835 | 1,112 |
| 288 | 99.59% | 99.99% | 99.60% | 56,347/8,024,958 | 10,835 |

完全一致ではない。描画境界のアンチエイリアスや重複描画等の差を含む。実験時のライブラリ: PyMuPDF 1.26.6, pypdf 6.21.4, Pillow 13.0.0。公式様式の第2頁、画像のみPDF、傾き・色・曲線、正確な文字描画、項目意味・提出可否、Chromium印刷およびPortfolio工房連携は対象外。

## 責務分離

- PDFのベクター情報・文字配置は将来の入力アダプター。独自PDFパーサーは実装しない。実験の既存ライブラリを製品依存に追加しない。
- [Ironmate](https://github.com/myon-bioinformatics/Ironmate/tree/9d71d041129736ba3335e854686ba2a97076b057) の厳密なTOON読み書きで座標構造を往復確認。生成SVGも `xml to-toon`→`from-toon`→`diff --against` で structure_equal=true, changes=[]。木形式のTOONは23,346 Bであり、座標辞書のTOONと区別する。
- Markdownは原稿・出典・項目ID等を持つ。PSWBは既存UIと入力、DRAWは表データ・数式を必要とする場合のみ、Chromiumは完成したHTMLのPDF出力。PDF工房でこれらを統合する候補であり、実装済みではない。

## 座標原本（TOON）

矩形の l,t,r,b は x,y 配列内の0始まりの番号。page と strokes の数値は0.01 pt単位の整数で、stroke.dashも同単位。背景は白。色や複雑な図形はこの試験の入力制約として拒否する。

```toon
unit: 0.01pt
page:
  width: 59532
  height: 84204
x[47]: 3324,3372,4368,4416,4464,4512,4944,9110,9158,14354,14402,14666,14714,18160,18161,22468,22469,22517,27173,27221,28120,28121,28217,30655,31639,31687,31735,31783,37459,37507,37759,37807,38647,38743,42189,42190,42238,43233,43234,43282,54022,55752,55800,55848,55896,56892,56940
y[46]: 6180,6228,8532,8676,13538,13634,18278,18374,23042,23186,41213,41261,44729,44777,48751,48895,50155,50203,52075,52123,54451,54499,58771,58819,59983,60031,61831,61879,63811,63859,65791,65839,65840,67642,67690,69490,69538,73042,73090,74266,74410,76342,76390,76486,76894,76942
rects[113]{l,t,r,b}:
  0,0,46,1
  0,1,1,31
  0,32,1,44
  0,44,46,45
  2,2,5,4
  2,2,34,3
  2,4,20,5
  2,5,5,6
  2,6,44,7
  2,7,5,14
  2,14,44,15
  3,16,37,17
  3,17,4,18
  3,18,37,19
  3,19,4,20
  3,20,26,21
  3,21,4,24
  3,24,15,25
  3,25,4,31
  3,32,4,35
  3,35,13,36
  3,36,4,41
  3,41,15,42
  5,8,41,9
  6,10,23,11
  6,12,40,13
  7,21,8,24
  7,25,8,26
  7,26,15,27
  7,27,8,28
  7,28,15,29
  7,29,8,30
  7,30,15,31
  7,32,8,33
  7,33,15,34
  7,34,8,35
  7,36,8,37
  7,37,13,38
  7,38,8,41
  9,17,10,18
  9,19,10,20
  11,3,12,4
  14,35,26,36
  14,37,26,38
  16,24,26,25
  16,25,17,26
  16,26,26,27
  16,27,17,28
  16,28,26,29
  16,29,17,30
  16,30,26,31
  16,32,17,33
  16,33,26,34
  16,34,17,35
  16,36,17,37
  16,38,17,41
  16,41,24,42
  18,36,19,37
  18,38,19,41
  21,4,34,5
  21,5,22,6
  24,39,27,41
  24,39,44,40
  24,41,44,43
  25,17,26,18
  25,19,26,20
  25,21,26,22
  25,22,37,23
  25,23,26,24
  25,25,26,26
  25,27,26,28
  25,29,26,30
  25,32,26,33
  25,34,26,35
  25,36,26,37
  25,38,26,39
  28,17,29,18
  28,19,29,22
  30,40,31,41
  32,5,33,6
  35,2,44,3
  35,3,36,4
  35,4,44,5
  38,16,43,17
  38,17,39,20
  38,20,43,21
  38,21,39,22
  38,22,43,23
  41,2,44,4
  41,5,44,6
  41,7,44,14
  41,39,44,41
  42,18,43,19
  42,24,43,25
  42,26,43,27
  42,28,43,29
  42,30,43,31
  42,33,43,34
  42,35,43,36
  42,37,43,38
  43,17,44,18
  43,19,44,20
  43,21,44,22
  43,23,44,24
  43,25,44,26
  43,27,44,28
  43,29,44,30
  43,32,44,33
  43,34,44,35
  43,36,44,37
  43,38,44,39
  45,1,46,31
  45,32,46,44
strokes[1]:
  - x1: 4512
    y1: 14894
    x2: 28121
    y2: 14894
    width: 48
    dash[2]: 144,48
```

## 再現手順

シェルで原本を `source.pdf` として取得しSHA-256を照合、隣に上記の固定版Ironmateを `iron/`、BTKを `btk/` として取得する。既に利用可能なPDF実験用ライブラリのある隔離環境で、以下を順に `trial.py`、`regions.py` として実行する。出力ファイルは作業ディレクトリに限定。製品依存・CI設定は変更しない。

```python
from pathlib import Path
from collections import defaultdict, Counter
import hashlib, json, sys, re
import fitz, pypdf
from PIL import Image
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path('iron').resolve()))
from ironlib.json_structure import dump_toon,parse_toon
sys.path.insert(0,str(Path('btk').resolve()))
from btklib.image_diff import compare,load
source=Path('source.pdf')
doc=fitz.open(source);p=doc[0]
q=lambda v:round(v*100)
# Scope: first blank form only; reject anything outside opaque black rectangles and one dashed stroke.
rects=[];strokes=[]
for d in p.get_drawings():
    item,=d['items']
    if d['type']=='f' and d['fill']==(0,0,0) and d['fill_opacity']==1 and item[0]=='re':
        rects.append(tuple(q(v) for v in item[1]))
    elif d['type']=='s' and d['color']==(0,0,0) and item[0]=='l':
        a,b=item[1:]; strokes.append(dict(x1=q(a.x),y1=q(a.y),x2=q(b.x),y2=q(b.y),width=q(d['width']),dash=[q(float(x)) for x in re.findall(r'[-.\d]+',d['dashes'].split(']')[0])]))
    else:raise ValueError('unsupported vector')
def merge_axis(rects, axis):
  groups=defaultdict(list)
  for a,b,c,d in rects:
    if axis==0:groups[b,d].append((a,c))
    else:groups[a,c].append((b,d))
  out=[]
  for (u,v),intervals in groups.items():
    merged=[]
    for a,b in sorted(intervals):
      if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],b))
      else:merged.append((a,b))
    out.extend((a,u,b,v) if axis==0 else (u,a,v,b) for a,b in merged)
  return sorted(out)
unique=sorted(set(rects));merged=unique
while True:
  new=merge_axis(merge_axis(merged,0),1)
  if new==merged:break
  assert len(new)<=len(merged)
  merged=new
# Coordinate axes shared by rectangles, no run-length code or merged-cell semantics.
xs=sorted({x for a,b,c,d in merged for x in (a,c)});ys=sorted({y for a,b,c,d in merged for y in (b,d)})
data={'unit':'0.01pt','page':{'width':q(p.rect.width),'height':q(p.rect.height)},'x':xs,'y':ys,
      'rects':[{'l':xs.index(a),'t':ys.index(b),'r':xs.index(c),'b':ys.index(d)} for a,b,c,d in merged],'strokes':strokes}
raw={**{k:v for k,v in data.items() if k not in ('x','y','rects')},'rects':[{'l':a,'t':b,'r':c,'b':d} for a,b,c,d in rects]}
toon=dump_toon(data);Path('geometry.toon').write_text(toon);assert parse_toon(toon)==data
dec=parse_toon(toon)
w,h=dec['page']['width']/100,dec['page']['height']/100
svg=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','width':f'{w}pt','height':f'{h}pt','viewBox':f'0 0 {w} {h}'})
for r in dec['rects']:
  a,b,c,d=dec['x'][r['l']]/100,dec['y'][r['t']]/100,dec['x'][r['r']]/100,dec['y'][r['b']]/100
  ET.SubElement(svg,'rect',dict(x=f'{a:.2f}',y=f'{b:.2f}',width=f'{c-a:.2f}',height=f'{d-b:.2f}',fill='#000000'))
for s in dec['strokes']:
  ET.SubElement(svg,'line',{**{k:f'{s[k]/100:.2f}' for k in ('x1','y1','x2','y2')},'stroke':'#000000','stroke-width':f"{s['width']/100:.2f}",'stroke-dasharray':' '.join(f'{v/100:.2f}' for v in s['dash']),'stroke-linecap':'butt'})
Path('geometry.svg').write_bytes(ET.tostring(svg,encoding='utf-8'))
# Independent ground truth: strip only text commands from original content, NOT rebuilt rectangles.
writer=pypdf.PdfWriter(); writer.append(str(source),pages=[0]);writer.remove_text();writer.write('reference-no-text.pdf')
ref=fitz.open('reference-no-text.pdf');assert not ref[0].get_text().strip();assert len(ref[0].get_drawings())==len(p.get_drawings())
render=fitz.open(stream=Path('geometry.svg').read_bytes(),filetype='svg');restored=fitz.open(stream=render.convert_to_pdf(),filetype='pdf');restored.save('rebuilt.pdf')
print('sizes',p.rect,ref[0].rect,restored[0].rect)
print('COUNTS',len(rects),len(unique),len(merged),len(xs),len(ys),len(strokes),'TOON bytes',len(dump_toon(raw).encode()),len(toon.encode()),'source sha256',hashlib.sha256(source.read_bytes()).hexdigest())
# Use the same raster engine for both PDF inputs; BTK computes exact/tolerant difference.
for dpi in (72,144,288):
    for name,page in [('reference',ref[0]),('rebuilt',restored[0]),('full',p)]:
        page.get_pixmap(dpi=dpi,alpha=False).save(f'{name}-{dpi}.png')
    a,b=load(f'reference-{dpi}.png'),load(f'rebuilt-{dpi}.png')
    print('BTK',dpi,compare(a,b), 'tolerant',compare(a,b,tolerance=16))
    # Binary black-mask with the same 128 luma threshold for both; BTK differences = symmetric difference.
    counts=[]
    for name in ('reference','rebuilt'):
        mask=Image.open(f'{name}-{dpi}.png').convert('L').point(lambda v:0 if v<128 else 255).convert('RGB')
        counts.append(mask.histogram()[0]);mask.save(f'{name}-mask-{dpi}.png')
    diff=compare(load(f'reference-mask-{dpi}.png'),load(f'rebuilt-mask-{dpi}.png'))['changed']
    inter=(sum(counts)-diff)/2;union=(sum(counts)+diff)/2
    print('blackmask',dpi,counts,diff,'IoU',inter/union,'recall',inter/counts[0],'precision',inter/counts[1])
    print('full w/out text',dpi,compare(load(f'full-{dpi}.png'),b))
```

```python
from pathlib import Path
import sys
sys.path.insert(0,str(Path('iron').resolve()))
from ironlib.json_structure import parse_toon
d=parse_toon(Path('geometry.toon').read_text())
xs=sorted(set(d['x']+[0,d['page']['width']]))
ys=sorted(set(d['y']+[0,d['page']['height']]))
# Discrete exact coordinate-cell topology, NOT raster run length.
filled=set()
for r in d['rects']:
    l,t,rr,b=(d['x'][r['l']],d['y'][r['t']],d['x'][r['r']],d['y'][r['b']])
    for ix in range(xs.index(l),xs.index(rr)):
        for iy in range(ys.index(t),ys.index(b)):filled.add((ix,iy))
empty={(i,j) for i in range(len(xs)-1) for j in range(len(ys)-1)}-filled
groups=[]
while empty:
    seed=min(empty);empty.remove(seed); seen={seed}; queue=[seed]
    while queue:
        i,j=queue.pop()
        for pt in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)):
            if pt in empty:empty.remove(pt);seen.add(pt);queue.append(pt)
    left=min(i for i,j in seen); right=max(i for i,j in seen)+1
    top=min(j for i,j in seen); bottom=max(j for i,j in seen)+1
    area=sum((xs[i+1]-xs[i])*(ys[j+1]-ys[j]) for i,j in seen)
    exterior=left==0 or top==0 or right==len(xs)-1 or bottom==len(ys)-1
    rectangular=area==(xs[right]-xs[left])*(ys[bottom]-ys[top])
    groups.append(dict(exterior=exterior,rectangular=rectangular,bbox_pt=[v/100 for v in(xs[left],ys[top],xs[right],ys[bottom])],area_pt2=area/10000))
print('coordinate cells',(len(xs)-1)*(len(ys)-1),'groups',len(groups),'internal',sum(not g['exterior'] for g in groups),'internal rectangular',sum(not g['exterior'] and g['rectangular'] for g in groups))
print('largest',sorted([g for g in groups if not g['exterior']],key=lambda g:g['area_pt2'],reverse=True)[:5])
```
