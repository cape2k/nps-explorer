(function(){
var GN=["National parks","Monuments and memorials","Historic sites and battlefields","Recreation areas, shores and rivers","Other units"];
var SHORT=["National parks","Monuments","Historic sites","Recreation areas","Other"];
var NST={APPA:1,IATR:1,NATT:1,NEEN:1,NOCO:1,POHE:1},NGT={IAFL:1},ZM={PARA:8.5,ALEU:6,VICR:9.5,AMME:11};
var TRL={"IAFL":5.5,"APPA":5,"IATR":6.8,"NATT":7,"NEEN":7.5,"NOCO":4.8,"POHE":6.5,"ALKA": 8.5, "BUOV": 5.5, "CALI": 5, "CAJO": 6.3, "ELCA": 6.5, "ELTE": 5.8, "JUBA": 6.3, "LECL": 4.8, "MOPI": 5.5, "OLSP": 5.3, "OREG": 5, "OVVI": 7, "POEX": 5, "SAFE": 5.5, "SEMO": 9, "STSP": 7.5, "TRTE": 5.2, "WARO": 5.8},TRLBL={"IAFL":"Ice Age Floods Trail","AMME":"American Memorial Park","CIBS":"Carlisle Indian School","DSDS":"Desert Storm Memorial","LOEA":"Tenement Museum","ALEU":"Aleutian WWII","APPA":"Appalachian Trail","IATR":"Ice Age Trail","NATT":"Natchez Trace Trail","NEEN":"New England Trail","NOCO":"North Country Trail","POHE":"Potomac Heritage Trail","ALKA": "Ala Kahakai Trail", "BUOV": "Butterfield Overland Trail", "CALI": "California Trail", "CAJO": "Captain John Smith Trail", "ELCA": "Camino Real de Tierra Adentro", "ELTE": "Camino Real de los Tejas", "JUBA": "Anza Trail", "LECL": "Lewis & Clark Trail", "MOPI": "Mormon Pioneer Trail", "OLSP": "Old Spanish Trail", "OREG": "Oregon Trail", "OVVI": "Overmountain Victory Trail", "POEX": "Pony Express Trail", "SAFE": "Santa Fe Trail", "SEMO": "Selma to Montgomery Trail", "STSP": "Star-Spangled Banner Trail", "TRTE": "Trail of Tears", "WARO": "Washington-Rochambeau Route"};
var DR=/\b(National (?:Historical Park and (?:Ecological )?Preserve|Historical Park|Historic Site|Military Park|Battlefield Park|Battlefield Site|Battlefield|Recreation Area|Park & Preserve|Monument & Preserve|Monument|Memorial Parkway|Memorial|Seashore|Lakeshore|Preserve|Scenic Riverways|Scenic Riverway|Scenic River|Wild and Scenic River|River & Recreation Area|Recreational River|River|Reserve|Historical Reserve|Historic Area|Park))$/;function desig(p){var m=DR.exec(p[1]);return m?m[1]:""}
// "(434) 352-8987 ext. 226" -> "4343528987,226": the comma makes the phone pause before the extension.
function telNum(s){var m=/^(.*?)\s*(?:ext\.?|x|#)\s*(\d+)\s*$/i.exec(s),d=(m?m[1]:s).replace(/\D/g,"");return m?d+","+m[2]:d}
function kind(p){var c=p[0];return TRL[c]?(NST[c]?"National Scenic Trail":NGT[c]?"National Geologic Trail":"National Historic Trail"):(desig(p)||SHORT[p[5]])}
var P=[],VC={},INFO={},SB={},GEO=null,NE=null,PB={},byCode={};
var state={q:"",groups:{},st:"",trails:false,hideClosed:false,sel:null,vcAll:false,sort:"name",prevSort:"name",loc:null,locBusy:false,routes:true,hid:{}};
var $=function(i){return document.getElementById(i)};
var reduce=matchMedia("(prefers-reduced-motion:reduce)").matches;
var PINIDS=["pins0","pins1","pins2","pins3","pins4"];var map,popup,vcMarkers=[],vcHandlers=false,stMarkers=[],ready=false,LBL={};
function css(n){return getComputedStyle(document.documentElement).getPropertyValue(n).trim()}
function fmt(n){return n==null?"–":n.toLocaleString("en-US")}
function acres(n){return n==null?"Acreage not listed":n===0?"Under 1 acre":fmt(n)+" acres"}
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}

/* ---------- icons ---------- */
var ARROW="M0-1.06 .9.3C.96.72.4.95 0 1.12-.4.95-.96.72-.9.3z",PEAK="M-.56.62-.16.0.04.3.28-.16.56.62z";
var SHAPE=[ARROW,ARROW,ARROW,ARROW,ARROW];
var GC=["#2E7D4F","#2E7D4F","#2E7D4F","#2E7D4F","#2E7D4F"],DOTY=[.1,0,.05,.3,0];
function shapeSvg(g,w){return'<svg class="shp" width="'+w+'" height="'+w+'" viewBox="-1.15 -1.15 2.3 2.3" aria-hidden="true"><path d="'+ARROW+'" style="fill:var(--green)" stroke="#fff" stroke-width=".14" stroke-linejoin="round"/><path d="'+PEAK+'" fill="#fff"/></svg>'}
function pinImage(g,w){
  var r=2,c=document.createElement("canvas");c.width=c.height=w*r;var x=c.getContext("2d");x.scale(r,r);
  x.translate(w/2,w/2);var s=w/2-2;x.scale(s,s);var p=new Path2D(SHAPE[g]);
  x.fillStyle=css("--green");x.fill(p);x.lineWidth=1.8/s;x.lineJoin="round";x.strokeStyle="#fff";x.stroke(p);
  x.fillStyle="#fff";x.fill(new Path2D(PEAK));
  return{width:w*r,height:w*r,data:x.getImageData(0,0,w*r,w*r).data};
}
function selImage(){var w=46,r=2,c=document.createElement("canvas");c.width=c.height=w*r;var x=c.getContext("2d");x.scale(r,r);x.beginPath();x.arc(w/2,w/2,18,0,6.2832);x.lineWidth=7;x.strokeStyle="#fff";x.stroke();x.lineWidth=4;x.strokeStyle=css("--gold");x.stroke();return{width:w*r,height:w*r,data:x.getImageData(0,0,w*r,w*r).data}}
function addIcons(){
  for(var g=0;g<5;g++){var n="pin"+g;if(map.hasImage(n))map.removeImage(n);map.addImage(n,pinImage(g,26),{pixelRatio:2})}
  if(map.hasImage("pinsel"))map.removeImage("pinsel");map.addImage("pinsel",selImage(),{pixelRatio:2});
}

/* ---------- data helpers ---------- */
function stl(p){return[p[6]].concat(p[7]||[]).join(", ")}
function inState(p,s){return p[6]===s||(p[7]&&p[7].indexOf(s)>-1)}
function vcFor(c){return VC[c]||[]}
/* Some visitor center names carry a closure note ("... - Closed until further notice (11/6/2026)").
   vcName splits it off: returns [clean name, short status or "", original note]. Names that do not end in such a note are returned unchanged. */
var VCST=/\s*(?:[-\u2013\u2014:,]\s*)?\(?\s*(temporarily closed|closed(?: until further notice)?)\s*\)?(?:\s*\(\d{1,2}\/\d{1,2}\/\d{2,4}\))?\s*$/i;
function vcName(v){var n=v[0],m=VCST.exec(n);if(!m||m.index<3)return[n,"",""];var st=m[1].toLowerCase();return[n.slice(0,m.index),st.charAt(0).toUpperCase()+st.slice(1),n.slice(m.index).replace(/^[\s\-\u2013\u2014:,]+/,"").replace(/^\((.*)\)$/,"$1")]}
function vcLabel(v){var x=vcName(v);return esc(x[0])+(x[1]?' <span class="vctag" title="'+esc(x[2])+'">'+esc(x[1])+"</span>":"")}
function shortName(n){var t=n.replace(/\s+National\s.*$/,"").replace(/\s+(Memorial|Battlefield|Historic|Monument|Preserve|Parkway|Recreation).*$/,"");return t.length>=5?t:n}
/* Today's status from the NPS snapshot. A snapshot over a week old can't say what is open today. */
function snapStale(){var V=INLINE["visit.json"],a=V?ageDays(V.asof):null;return a==null||a>7}
/* NPS dates are "last indexed", so an old alert may still be true: it is folded away, never dropped */
var OLD_ALERT_DAYS=365;
function oldAlert(a){var n=ageDays(a.l);return n!=null&&n>OLD_ALERT_DAYS}
function agoText(s){var n=ageDays(s);if(n==null||n<0)return"";if(n<1)return"today";
  var u=n<60?[n,"day"]:n<730?[Math.floor(n/30.44),"month"]:[Math.floor(n/365.25),"year"];return u[0]+" "+u[1]+(u[0]===1?"":"s")+" ago"}
function statusOf(p){
  var V=INLINE["visit.json"],r=V&&V.parks&&V.parks[p[0]];
  if(!r)return null;
  if(openToday(r.h||[],nowIn(zoneOf(p)).iso,nowIn(zoneOf(p)).day)==="Closed")return"closed";
  return(r.a||[]).some(function(a){return/closure/i.test(a.c||"")&&!oldAlert(a)})?"alert":null;
}
function statusTag(p){
  var s=statusOf(p);if(!s)return"";
  var old=snapStale(),when=old?" (as of "+fmtD(INLINE["visit.json"].asof,true)+")":"";
  return'<br><span class="tag'+(old?" old":"")+'">'+(s==="closed"?(old?"Closed":"Closed today"):"Closure alert")+when+"</span>";
}
function pass(p){
  if(state.hideClosed&&statusOf(p)==="closed")return false;
  if(state.st&&!inState(p,state.st))return false;
  
  var any=false;for(var g in state.groups){if(state.groups[g])any=true}
  /* designation chips pick regular units, the Trails toggle picks trails; when both are used they add together */
  var tr=!!TRL[p[0]];
  if(any||state.trails){if(tr?!state.trails:!(any&&state.groups[p[5]]))return false}
  return true;
}
/* zoom tiers: national parks always show; the rest appear by size as you zoom in */
var TIER={},/* tier 0 (national parks) always shows; tiers 1-4 appear at these map zoom levels */
TMIN=[0,4,5,6,7],TN=5;
function computeTiers(){
  var rest=P.filter(function(p){return p[5]!==0&&!TRL[p[0]]}).sort(function(a,b){return (b[4]||0)-(a[4]||0)});
  P.forEach(function(p){if(p[5]===0)TIER[p[0]]=0;else if(TRL[p[0]])TIER[p[0]]=1});
  rest.forEach(function(p,i){TIER[p[0]]=i<45?1:i<110?2:i<200?3:4});
}
function filtering(){return !!(state.st||state.trails||Object.keys(state.groups).some(function(g){return state.groups[g]}))}
/* while any filter is active the result set is small, so every match shows at every zoom */
function tierOf(p){return filtering()?0:(TIER[p[0]]||0)}
function feats(){
  return P.filter(function(p){return pass(p)&&!TB[p[0]]}).map(function(p){return{type:"Feature",properties:{c:p[0],g:p[5],t:tierOf(p)},geometry:{type:"Point",coordinates:[p[2],p[3]]}}});
}
/* area of one outline ring on the sphere, in acres */
function ringAcres(r){
  var s=0,D=Math.PI/180;
  for(var i=0;i<r.length-1;i++){var a=r[i],b=r[i+1];s+=(b[0]-a[0])*D*(2+Math.sin(a[1]*D)+Math.sin(b[1]*D))}
  return Math.abs(s)*6371008.8*6371008.8/2/4046.86;
}
/* PA holds each unit's outline area (outer rings less holes); say so when it is far from the listed acreage */
var PA={};
function outlineNote(p){
  var k=p[4]>0&&PA[p[0]]!=null?PA[p[0]]/p[4]:1;
  if(k<.5)return"The green outline covers much less than the listed area, so it may be incomplete.";
  if(k>2)return"The green outline covers much more than the listed area, so it may not match the unit's limits.";
  return"The green outline is the NPS boundary, simplified for the web.";
}
function circle(lng,lat,acres,n){
  var rad=Math.sqrt(acres*4046.86/Math.PI),R=6371008.8,out=[];
  for(var i=0;i<=n;i++){var b=i/n*2*Math.PI,d=rad/R,la=lat*Math.PI/180,lo=lng*Math.PI/180;
    var la2=Math.asin(Math.sin(la)*Math.cos(d)+Math.cos(la)*Math.sin(d)*Math.cos(b));
    var lo2=lo+Math.atan2(Math.sin(b)*Math.sin(d)*Math.cos(la),Math.cos(d)-Math.sin(la)*Math.sin(la2));
    out.push([lo2*180/Math.PI,la2*180/Math.PI])}
  return out;
}

/* ---------- map ---------- */
var MC;
function isDark(){var t=document.documentElement.getAttribute("data-theme");return t==="dark"||(t!=="light"&&matchMedia("(prefers-color-scheme:dark)").matches)}
function pal(){return isDark()?{sea:"#0e1b22",land:"#1b221c",neigh:"#151a16",coast:"#62766a",state:"#7f9283",country:"#9aab97",park:"#386a3c",parkline:"#8fd69a",river:"#1d4457",
  rcase1:"#3a2f1c",rfill1:"#8c7640",rcase2:"#2f2819",rfill2:"#6b5c36",
  wood:"#1b2a1d",grass:"#1e281f",farm:"#1b211b",dry:"#262a20",ice:"#2a3338",lab:"#d6dccb",rlab:"#c9c2a8",wlab:"#6fa3bb",halo:"#0e1411",path:"#8a7a5a",minor:"#4d594d",minorc:"#2c342d",secc:"#3a321c",sec:"#74683c"}:
 {sea:"#aad3df",land:"#f3f1e6",neigh:"#e8e6d8",coast:"#c2bcab",state:"#a8957a",country:"#7c6a52",park:"#b9d9a0",parkline:"#4f8a3c",river:"#aad3df",
  rcase1:"#b39a6b",rfill1:"#f1d9a0",rcase2:"#c4ae85",rfill2:"#f6e8c3",
  wood:"#dde6c6",grass:"#e7ecd3",farm:"#f0efdf",dry:"#ece3cd",ice:"#f4f8f8",lab:"#3f3d31",rlab:"#6a5a3c",wlab:"#4f87a0",halo:"#fffef6",path:"#9a7b55",minor:"#ffffff",minorc:"#d8d2bf",secc:"#d2c3a1",sec:"#fbf3de"}}
function fc(a){return{type:"FeatureCollection",features:a}}
var VEC=false,DEMON=true,VECIDS=[];
var TILEJSON="https://tiles.openfreemap.org/planet",DEMTILES="https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png",GLYPHS="https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf";
function Z(){return["interpolate",["linear"],["zoom"]].concat([].slice.call(arguments))}
function bgExpr(){return VEC?Z(5.5,MC.sea,6.5,MC.land):MC.sea}
function lcExpr(){return["match",["get","class"],"wood",MC.wood,"grass",MC.grass,"wetland",MC.grass,"farmland",MC.farm,"sand",MC.dry,"rock",MC.dry,"ice",MC.ice,MC.land]}
function hillPaint(){var d=isDark();return{"hillshade-exaggeration":d?.55:.5,"hillshade-shadow-color":d?"#000000":"#5b5a46","hillshade-highlight-color":d?"#46524a":"#fffdf2","hillshade-accent-color":d?"#1a221c":"#8f8c70"}}
function rd(id,cls,mz,col,w){return{id:id,type:"line",source:"omt","source-layer":"transportation",minzoom:mz,filter:["match",["get","class"],cls,true,false],layout:{"line-cap":"round","line-join":"round"},paint:{"line-color":col,"line-width":w}}}
function lbl(id,sl,mz,filter,layout,paint){var o={id:id,type:"symbol",source:"omt","source-layer":sl,minzoom:mz,layout:layout,paint:paint};if(filter)o.filter=filter;return o}
/* vector basemap layers (OpenMapTiles schema): landcover, water, roads, trails, labels */
function vecBelow(){return[
  {id:"v_lc",type:"fill",source:"omt","source-layer":"landcover",paint:{"fill-color":lcExpr(),"fill-opacity":Z(3,0,5,.9)}}]}
function vecWater(){return[
  {id:"v_water",type:"fill",source:"omt","source-layer":"water",paint:{"fill-color":MC.sea}},
  {id:"v_wway",type:"line",source:"omt","source-layer":"waterway",minzoom:7.5,filter:["match",["get","class"],["river","stream","canal"],true,false],layout:{"line-cap":"round"},paint:{"line-color":MC.river,"line-width":Z(8,.6,12,1.8,14,3.2)}}]}
function vecAbove(){return[
  {id:"v_path",type:"line",source:"omt","source-layer":"transportation",minzoom:11,filter:["match",["get","class"],["path","track"],true,false],layout:{"line-cap":"round"},paint:{"line-color":MC.path,"line-width":Z(11,.6,14,1.4),"line-dasharray":[2,1.5]}},
  rd("v_minor",["minor","service"],11,MC.minor,Z(11,.5,14,3)),
  rd("v_tert_c",["tertiary"],9.5,MC.minorc,Z(9.5,1.2,14,6)),rd("v_tert",["tertiary"],9.5,MC.minor,Z(9.5,.5,14,4)),
  rd("v_sec_c",["secondary"],8.5,MC.secc,Z(8.5,1.4,14,7.4)),rd("v_sec",["secondary"],8.5,MC.sec,Z(8.5,.6,14,5)),
  rd("v_pri_c",["primary"],7,MC.rcase2,Z(7,1.5,14,8.4)),rd("v_pri",["primary"],7,MC.rfill2,Z(7,.7,14,6)),
  rd("v_maj_c",["motorway","trunk"],5.5,MC.rcase1,Z(5.5,1.4,10,4,14,10)),rd("v_maj",["motorway","trunk"],5.5,MC.rfill1,Z(5.5,.6,10,2.6,14,7))]}
function vecLabels(){var T=function(c,h,w){return{"text-color":c,"text-halo-color":h,"text-halo-width":w}};return[
  lbl("v_roadlbl","transportation_name",10,["match",["get","class"],["motorway","trunk","primary","secondary","tertiary"],true,false],{"symbol-placement":"line","text-field":["coalesce",["get","name:en"],["get","name"],["get","ref"]],"text-font":["Noto Sans Regular"],"text-size":Z(10,9,14,12),"symbol-spacing":380},T(MC.rlab,MC.halo,1.4)),
  lbl("v_wlbl","water_name",3,null,{"text-field":["coalesce",["get","name:en"],["get","name"]],"text-font":["Noto Sans Italic"],"text-size":Z(3,10,8,12,12,14),"text-letter-spacing":.08,"text-max-width":7},T(MC.wlab,MC.halo,1)),
  lbl("v_peak","mountain_peak",9,null,{"text-field":["coalesce",["get","name:en"],["get","name"]],"text-font":["Noto Sans Italic"],"text-size":Z(9,10,13,12),"text-anchor":"top","text-offset":[0,.3],"text-max-width":7},T(MC.rlab,MC.halo,1.4)),
  lbl("v_place","place",6.5,["match",["get","class"],["city","town","village"],true,false],{"text-field":["coalesce",["get","name:en"],["get","name"]],"text-font":["Noto Sans Regular"],"text-size":Z(7,11,10,14),"text-max-width":8},T(MC.lab,MC.halo,1.6))]}
function buildStyle(){
  /* the initial style holds only bundled data, so the map always loads even offline; terrain and vector tiles are added after load (addTerrain) */
  MC=pal();
  var W=function(a,b,c,d){return["interpolate",["linear"],["zoom"],a,b,c,d]};
  return{version:8,glyphs:GLYPHS,sources:{
    neigh:{type:"geojson",data:GEO.neigh},
    states:{type:"geojson",data:GEO.states},
    sborder:{type:"geojson",data:GEO.stateBorders},
    nation:{type:"geojson",data:GEO.nation},
    lakes:{type:"geojson",data:fc(NE.lakes)},
    rivers:{type:"geojson",data:fc(NE.rivers)},
    roads:{type:"geojson",data:fc(NE.roads)},
    ppoly:{type:"geojson",data:fc(NE.parks)}
  },layers:[
    {id:"sea",type:"background",paint:{"background-color":MC.sea}},
    {id:"neigh",type:"fill",source:"neigh",paint:{"fill-color":MC.neigh}},
    {id:"land",type:"fill",source:"states",paint:{"fill-color":MC.land}},
    {id:"lakes",type:"fill",source:"lakes",paint:{"fill-color":MC.sea}},
    {id:"rivers",type:"line",source:"rivers",paint:{"line-color":MC.river,"line-width":W(3,.6,9,2.4)}},
    {id:"coast",type:"line",source:"nation",paint:{"line-color":MC.coast,"line-width":.7}},
    {id:"ppoly",type:"fill",source:"ppoly",paint:{"fill-color":MC.park,"fill-opacity":.7}},
    {id:"ppline",type:"line",source:"ppoly",paint:{"line-color":MC.parkline,"line-width":W(3,.6,9,1.6)}},
    {id:"sb",type:"line",source:"sborder",paint:{"line-color":MC.state,"line-width":W(3,.8,8,1.4),"line-dasharray":[4,2]}},
    {id:"cb",type:"line",source:"neigh",paint:{"line-color":MC.country,"line-width":W(3,.9,8,1.6)}},
    {id:"r2c",type:"line",source:"roads",minzoom:6.5,filter:["==",["get","k"],2],layout:{"line-cap":"round","line-join":"round"},paint:{"line-color":MC.rcase2,"line-width":W(6.5,1.4,10.5,4.6)}},
    {id:"r2",type:"line",source:"roads",minzoom:6.5,filter:["==",["get","k"],2],layout:{"line-cap":"round","line-join":"round"},paint:{"line-color":MC.rfill2,"line-width":W(6.5,.6,10.5,3)}},
    {id:"r1c",type:"line",source:"roads",minzoom:3.8,filter:["==",["get","k"],1],layout:{"line-cap":"round","line-join":"round"},paint:{"line-color":MC.rcase1,"line-width":W(3.8,1.4,10.5,6.4)}},
    {id:"r1",type:"line",source:"roads",minzoom:3.8,filter:["==",["get","k"],1],layout:{"line-cap":"round","line-join":"round"},paint:{"line-color":MC.rfill1,"line-width":W(3.8,.6,10.5,4.4)}}
  ]};
}
/* terrain + vector basemap, added after load so a blocked or slow tile host can never stop the map from starting */
function addTerrain(){
  try{
    watchTiles();
    map.addSource("omt",{type:"vector",url:TILEJSON});
    map.addSource("dem",{type:"raster-dem",tiles:[DEMTILES],encoding:"terrarium",tileSize:256,maxzoom:15});
    var add=function(a,before){a.forEach(function(l){map.addLayer(l,before);if(l.id.indexOf("v_")===0)VECIDS.push(l.id)})};
    add(vecBelow(),"lakes");
    map.addLayer({id:"hill",type:"hillshade",source:"dem",paint:hillPaint()},"lakes");
    var vw=vecWater();add([vw[0]],"rivers");add([vw[1]],"coast");
    add(vecAbove(),"r2c");add(vecLabels());
    setVec(true);
  }catch(e){setVec(false)}
}
/* switch between vector-tile detail and the built-in Natural Earth fallback */
function setVec(on){
  VEC=on;if(!map||!map.getLayer("sea"))return;
  VECIDS.forEach(function(id){if(map.getLayer(id))map.setLayoutProperty(id,"visibility",on?"visible":"none")});
  map.setPaintProperty("sea","background-color",bgExpr());
  map.setLayerZoomRange("lakes",0,on?5.5:24);map.setLayerZoomRange("rivers",0,on?7.5:24);
  map.setLayerZoomRange("r1c",3.8,on?5.5:24);map.setLayerZoomRange("r1",3.8,on?5.5:24);
  ["r2c","r2"].forEach(function(id){map.setLayoutProperty(id,"visibility",on?"none":"visible")});
  if(ready)updateCities();
}
function setDem(on){DEMON=on;if(map&&map.getLayer("hill"))map.setLayoutProperty("hill","visibility",on?"visible":"none")}
var omtOK=false,demOK=false,tilesWatched=false,mapFailed=false,loadTimer;
/* One loading message: the count line says it while the map starts. The overlay only repeats it for screen readers. */
function loadFail(msg){
  var l=$("loading");mapFailed=true;
  l.classList.add("err");l.classList.remove("done");l.hidden=false;
  $("loadMsg").textContent=msg;$("loadRetry").hidden=false;
  if(P.length)refreshList();
}
function dataError(msg){var e=new Error(msg);e.dataError=true;return e}
function loadReason(e){
  if(e&&e.dataError)return e.message;
  if(typeof maplibregl==="undefined")return navigator.onLine===false?"You are offline. The map needs a connection to start.":"The map library could not be downloaded. Check your connection, then try again.";
  if(e&&/webgl/i.test(e.message||""))return"This browser could not start the map because WebGL is off or unavailable.";
  return"The map could not start. Try again.";
}
function tileNote(msg,retry){
  var n=$("tileNote");
  if(!msg){n.hidden=true;return}
  $("tileMsg").textContent=msg;$("tileRetry").hidden=!retry;n.hidden=false;
}
function tileReason(e){
  var st=e&&e.error&&e.error.status,why=navigator.onLine===false?"you appear to be offline":st?"server error "+st:"the tile server did not respond";
  return"Detailed map tiles did not load ("+why+"). Showing the simple map.";
}
function retryTiles(){
  tileNote("Retrying the detailed map\u2026",false);
  omtOK=false;demOK=false;
  try{
    VECIDS.forEach(function(id){if(map.getLayer(id))map.removeLayer(id)});VECIDS=[];
    if(map.getLayer("hill"))map.removeLayer("hill");
    ["omt","dem"].forEach(function(s){if(map.getSource(s))map.removeSource(s)});
  }catch(err){}
  addTerrain();setDem(true);
}
function watchTiles(){
  if(tilesWatched)return;tilesWatched=true;
  map.on("sourcedata",function(e){if(!e.tile)return;if(e.sourceId==="omt"){omtOK=true;tileNote("")}if(e.sourceId==="dem")demOK=true});
  map.on("error",function(e){var id=e&&e.sourceId;
    if(id==="omt"&&!omtOK&&VEC)setTimeout(function(){if(!omtOK){setVec(false);tileNote(tileReason(e),true)}},3500);
    if(id==="dem"&&!demOK&&DEMON)setTimeout(function(){if(!demOK)setDem(false)},3500)});
}
function applyTheme(){
  if(!map||!map.getLayer("sea"))return;
  addIcons();MC=pal();styleTrails();
  var set=function(id,prop,val){if(map.getLayer(id))map.setPaintProperty(id,prop,val)};
  set("sea","background-color",bgExpr());set("neigh","fill-color",MC.neigh);set("land","fill-color",MC.land);set("lakes","fill-color",MC.sea);
  set("rivers","line-color",MC.river);set("coast","line-color",MC.coast);set("ppoly","fill-color",MC.park);set("ppline","line-color",MC.parkline);
  set("sb","line-color",MC.state);set("cb","line-color",MC.country);
  set("r2c","line-color",MC.rcase2);set("r2","line-color",MC.rfill2);set("r1c","line-color",MC.rcase1);set("r1","line-color",MC.rfill1);
  set("v_lc","fill-color",lcExpr());set("v_water","fill-color",MC.sea);set("v_wway","line-color",MC.river);
  set("v_path","line-color",MC.path);set("v_minor","line-color",MC.minor);set("v_tert_c","line-color",MC.minorc);set("v_tert","line-color",MC.minor);
  set("v_sec_c","line-color",MC.secc);set("v_sec","line-color",MC.sec);set("v_pri_c","line-color",MC.rcase2);set("v_pri","line-color",MC.rfill2);set("v_maj_c","line-color",MC.rcase1);set("v_maj","line-color",MC.rfill1);
  var hp=hillPaint();for(var k in hp)set("hill",k,hp[k]);
  [["v_roadlbl",MC.rlab],["v_wlbl",MC.wlab],["v_peak",MC.rlab],["v_place",MC.lab]].forEach(function(a){set(a[0],"text-color",a[1]);set(a[0],"text-halo-color",MC.halo)});
  set("extentfill","fill-color",css("--green-2"));set("extentline","line-color",css("--green"));
  var vp=vcPaint();for(var vk in vp)set("vcall",vk,vp[vk]);
}
/* ---------- city labels (HTML, no glyph server needed) ---------- */
var cityMk=[];
function cityMinZoom(r){return r<=1?3.4:r<=3?4.4:r<=5?5.4:r<=7?6.4:r<=9?7.4:8.4}
function updateCities(){
  cityMk.forEach(function(m){m.remove()});cityMk=[];
  var z=map.getZoom(),b=map.getBounds(),placed=[],n=0;
  var pc=P.filter(function(p){return pass(p)&&z>=TMIN[tierOf(p)]&&p[2]>=b.getWest()&&p[2]<=b.getEast()&&p[3]>=b.getSouth()&&p[3]<=b.getNorth()});
  pc.forEach(function(p){var pt=map.project([p[2],p[3]]);placed.push([pt.x-9,pt.y-9,pt.x+9,pt.y+9])});
  if(z>=5){
    pc.filter(function(p){return p[5]===0||z>=7}).sort(function(a,c){return (a[5]===0?0:1)-(c[5]===0?0:1)||(c[4]||0)-(a[4]||0)}).forEach(function(p){
      if(n>=45)return;var nm=LBL[p[0]]||p[1];
      var pt=map.project([p[2],p[3]]),w=nm.length*6.6+6,box=[pt.x+10,pt.y-9,pt.x+10+w,pt.y+9];
      for(var k=0;k<placed.length;k++){var q=placed[k];if(box[0]<q[2]&&box[2]>q[0]&&box[1]<q[3]&&box[3]>q[1])return}
      placed.push(box);n++;
      var el=document.createElement("div");el.className="pl";el.textContent=nm;
      cityMk.push(new maplibregl.Marker({element:el,anchor:"left",offset:[10,0]}).setLngLat([p[2],p[3]]).addTo(map));
    });
  }
  var cand=NE.cities.filter(function(c){return !(VEC&&z>=6.5)&&c[1]>=b.getWest()&&c[1]<=b.getEast()&&c[2]>=b.getSouth()&&c[2]<=b.getNorth()&&cityMinZoom(c[3])<=z}).sort(function(a,b){return b[4]-a[4]});
  for(var i=0;i<cand.length&&n<70;i++){
    var c=cand[i],pt=map.project([c[1],c[2]]),big=c[4]>1e6,w=c[0].length*(big?7:6)+14,h=16;
    var box=[pt.x-4,pt.y-h/2,pt.x-4+w,pt.y+h/2],hit=false;
    for(var k=0;k<placed.length;k++){var q=placed[k];if(box[0]<q[2]&&box[2]>q[0]&&box[1]<q[3]&&box[3]>q[1]){hit=true;break}}
    if(hit)continue;placed.push(box);n++;
    var el=document.createElement("div");el.className="cty"+(big?" big":"");el.innerHTML="<i></i><span></span>";el.lastChild.textContent=c[0];
    cityMk.push(new maplibregl.Marker({element:el,anchor:"left",offset:[-3,0]}).setLngLat([c[1],c[2]]).addTo(map));
  }
}
function initMap(){
  map=new maplibregl.Map({container:"map",style:buildStyle(),bounds:[[-126,23.5],[-65.5,50]],fitBoundsOptions:{padding:pad(20)},minZoom:1.5,maxZoom:13.5,attributionControl:false,renderWorldCopies:false,dragRotate:false,pitchWithRotate:false,fadeDuration:0});
  loadTimer=setTimeout(function(){if(!ready)loadFail("The map is taking too long to start. Check your connection, then try again.")},15000);
  map.touchZoomRotate.disableRotation();
  map.addControl(new maplibregl.NavigationControl({showCompass:false}),"top-right");
  // "Zoom to whole US" joins the zoom buttons' group, so there is a way back to the full view.
  var zo=document.querySelector("#map .maplibregl-ctrl-zoom-out"),home=document.createElement("button");
  home.type="button";home.className="ctrl-home";home.title=home.ariaLabel="Zoom to whole US";home.innerHTML='<span class="maplibregl-ctrl-icon" aria-hidden="true"></span>';
  home.onclick=function(){map.fitBounds([[-126,23.5],[-65.5,50]],{padding:pad(20),duration:reduce?0:700})};
  if(zo)zo.parentNode.appendChild(home);
  map.addControl(new maplibregl.ScaleControl({maxWidth:110,unit:"imperial"}),"bottom-right");
  map.addControl(new maplibregl.AttributionControl({compact:true,customAttribution:"Data: NPS (units, visitor centers, boundaries). Visitor center symbol: NPS Symbol Library. Natural Earth, US Census. Basemap: OpenFreeMap, OpenMapTiles, OpenStreetMap contributors. Terrain: Mapzen terrain tiles (USGS, NASA SRTM and others)"}),"bottom-right");
  map.on("load",function(){
    addIcons();addTerrain();
    map.addSource("extent",{type:"geojson",data:{type:"FeatureCollection",features:[]}});
    map.addLayer({id:"extentfill",type:"fill",source:"extent",paint:{"fill-color":css("--green-2"),"fill-opacity":.35}});
    map.addLayer({id:"extentline",type:"line",source:"extent",paint:{"line-color":css("--green"),"line-width":2,"line-dasharray":[2,1.5]}});
    map.addSource("vcs",{type:"geojson",data:vcFeatures()});
    map.addSource("parks",{type:"geojson",data:{type:"FeatureCollection",features:feats()}});
    for(var t=TN-1;t>=0;t--){map.addLayer({id:"pins"+t,type:"symbol",source:"parks",minzoom:TMIN[t],filter:["==",["get","t"],t],layout:{"icon-image":["concat","pin",["to-string",["get","g"]]],"icon-anchor":"center","icon-allow-overlap":true,"icon-ignore-placement":false,"icon-padding":t===0?0:3,"icon-size":["interpolate",["linear"],["zoom"],2,t===0?.5:.4,4,t===0?.62:.5,6,.72,8,.9,10,1],"symbol-sort-key":["-",4,["get","g"]]}})}
    if(TG)addTrailLayers();
    map.addSource("sel",{type:"geojson",data:{type:"FeatureCollection",features:[]}});
    map.addLayer({id:"selpin",type:"symbol",source:"sel",layout:{"icon-image":"pinsel","icon-anchor":"center","icon-allow-overlap":true}});
    
    map.on("moveend",refreshList);map.on("moveend",updateCities);map.on("click","ppoly",function(e){if(map.queryRenderedFeatures(e.point,{layers:PINIDS}).length)return;if(map.getLayer("trl_hit")&&map.queryRenderedFeatures(e.point,{layers:["trl_hit"]}).length)return;if(state.vcAll&&map.getLayer("vcall")&&map.queryRenderedFeatures(e.point,{layers:["vcall"]}).length)return;select(e.features[0].properties.c,true)});
    PINIDS.forEach(function(id){map.on("mousemove",id,function(e){
      map.getCanvas().style.cursor="pointer";var f=e.features[0],p=byCode[f.properties.c];
      popup.setLngLat(f.geometry.coordinates).setHTML(esc(p[1])).addTo(map)});
    map.on("mouseleave",id,function(){map.getCanvas().style.cursor="";popup.remove()});
    map.on("click",id,function(e){select(e.features[0].properties.c,true)});});
    
    stateLabels();ready=true;clearTimeout(loadTimer);mapFailed=false;$("loading").classList.remove("err");$("loadRetry").hidden=true;restoreView();refreshList();updateCities();showMe(true);var hideLoading=function(){var l=$("loading");if(l.classList.contains("done")||l.classList.contains("err"))return;l.classList.add("done");setTimeout(function(){l.hidden=true},400)};map.once("idle",hideLoading);setTimeout(hideLoading,5000);
    var h=location.hash.slice(1).toLowerCase();if(h&&byCode[h.toUpperCase()])select(h.toUpperCase(),!urlView.map,true);
    urlReady=true;writeUrl();
  });
  popup=new maplibregl.Popup({closeButton:false,closeOnClick:false,offset:[0,-16],maxWidth:"260px"});
}
function stateLabels(){
  var big={"Texas":1,"California":1,"Montana":1,"Colorado":1,"Utah":1,"Arizona":1,"Nevada":1,"Oregon":1,"Idaho":1,"Wyoming":1,"New Mexico":1,"Alaska":1,"Minnesota":1,"Kansas":1,"Nebraska":1,"South Dakota":1,"North Dakota":1,"Oklahoma":1,"Missouri":1,"Iowa":1,"Florida":1,"Georgia":1,"Michigan":1,"Washington":1,"Wisconsin":1,"Illinois":1,"Arkansas":1,"Louisiana":1,"Mississippi":1,"Alabama":1,"Ohio":1,"Pennsylvania":1,"New York":1,"North Carolina":1,"Virginia":1,"Kentucky":1,"Tennessee":1,"Maine":1,"Indiana":1};
  var cen={"Alaska":[-152.5,64.2],"Florida":[-81.9,28.2],"Michigan":[-84.7,44.2],"Louisiana":[-92.2,31],"Texas":[-99.3,31.4],"California":[-119.6,37.2],"Washington":[-120.5,47.4],"New York":[-75.5,42.9],"Maine":[-69.2,45.3],"Virginia":[-78.7,37.5],"Kentucky":[-85.3,37.6],"Hawaii":[-157.4,20.4]};
  GEO.states.features.forEach(function(f){
    var n=f.properties.n;if(!big[n]&&n!=="Hawaii")return;
    var c=cen[n]||centroid(f);if(!c)return;
    var el=document.createElement("div");el.className="stl";el.textContent=n;
    stMarkers.push(new maplibregl.Marker({element:el}).setLngLat(c).addTo(map));
  });
  var upd=function(){var z=map.getZoom(),on=z>=3.6&&z<6.2;stMarkers.forEach(function(m){m.getElement().style.display=on?"":"none"})};
  map.on("zoom",upd);upd();
}
function centroid(f){
  var g=f.geometry,rings=g.type==="Polygon"?[g.coordinates[0]]:g.coordinates.map(function(p){return p[0]});
  var best=null,ba=-1;rings.forEach(function(r){var a=0,cx=0,cy=0;for(var i=0,j=r.length-1;i<r.length;j=i++){var k=r[j][0]*r[i][1]-r[i][0]*r[j][1];a+=k;cx+=(r[j][0]+r[i][0])*k;cy+=(r[j][1]+r[i][1])*k}
    a/=2;if(Math.abs(a)>ba&&a){ba=Math.abs(a);best=[cx/(6*a),cy/(6*a)]}});return best}
/* closed centers are hollow and gray; s is the status read from the center's name, "" when open */
function vcPaint(){
  var shut=["!=",["get","s"],""];
  return{"circle-color":["case",shut,css("--pinring"),css("--vc")],"circle-stroke-color":["case",shut,css("--muted"),css("--pinring")],"circle-stroke-width":["case",shut,3,2]};
}
function vcFeatures(){
  var out=[];for(var c in VC){vcFor(c).forEach(function(v){out.push({type:"Feature",properties:{n:vcName(v)[0],s:vcName(v)[1],c:c},geometry:{type:"Point",coordinates:[v[1],v[2]]}})})}
  return{type:"FeatureCollection",features:out};
}

/* ---------- list / filters ---------- */
function inView(){
  if(!ready)return P.filter(pass);
  var b=map.getBounds();return P.filter(function(p){if(!pass(p))return false;if(state.st&&(VC[p[0]]||[]).some(function(v){return b.contains([v[1],v[2]])}))return true;var t=TB[p[0]];if(t)return t[0][0]<=b.getEast()&&t[1][0]>=b.getWest()&&t[0][1]<=b.getNorth()&&t[1][1]>=b.getSouth();return p[2]>=b.getWest()&&p[2]<=b.getEast()&&p[3]>=b.getSouth()&&p[3]<=b.getNorth()})
}
function dotSvg(g){return shapeSvg(g,16).replace('class="shp"','class="dot"')}
/* ---------- result count for screen readers ---------- */
/* #cnt is not a live region: the count changes on every pan, so announcing it directly would be constant chatter.
   A visually hidden live region is updated instead, once the map has stopped moving and the text has stopped changing.
   The first settled count (page load) is remembered silently, and nothing is announced while a park card hides the list. */
var liveEl=null,liveTimer=0,liveLast=null;
function liveRegion(){
  if(!liveEl){
    liveEl=document.createElement("div");liveEl.id="liveCount";liveEl.className="sr";
    liveEl.setAttribute("role","status");liveEl.setAttribute("aria-live","polite");liveEl.setAttribute("aria-atomic","true");
    document.body.appendChild(liveEl);
  }
  return liveEl;
}
function queueCountAnnounce(){
  liveRegion();
  clearTimeout(liveTimer);
  liveTimer=setTimeout(function settle(){
    if(!ready||$("listView").style.display==="none")return;
    if(map.isMoving()||map.isZooming()){liveTimer=setTimeout(settle,400);return}
    var t=$("cnt").textContent+" "+$("cntNote").textContent.replace(/\s*\u00b7\s*/g,", ");
    if(t===liveLast)return;
    var first=liveLast===null;liveLast=t;
    if(!first)liveEl.textContent=t;
  },700);
}
function refreshList(){
  if(!P.length)return;
  writeUrl();
  var up=ready||mapFailed;
  $("cntNote").textContent=up?(ready?"in this map view":"map not available")+(SORTNOTE[state.sort]||""):"";
  var v=inView().sort(sorter());
  $("cnt").textContent=up?fmt(v.length)+(v.length===1?" unit":" units"):"Loading "+fmt(P.length)+" parks\u2026";
  queueCountAnnounce();
  var ul=$("list");
  syncClear();if(!v.length){ul.innerHTML=emptyHtml();return}
  ul.innerHTML=v.slice(0,80).map(function(p){
    return'<li><button data-c="'+p[0]+'">'+dotSvg(p[5])+'<span><span class="nm">'+esc(p[1])+'</span><br><span class="meta"><b class="k">'+esc(kind(p))+'</b><br>'+esc(stl(p))+(p[4]!=null?" · "+acres(p[4]):"")+(state.loc&&DIST[p[0]]!=null?' · <span class="dist">'+fmtMi(DIST[p[0]])+' away</span>':"")+statusTag(p)+'</span></span></button></li>'}).join("")+
    (v.length>80?'<li class="empty">Showing the first 80 of '+fmt(v.length)+" units. Zoom in or add a filter to see the rest.</li>":"");
}
/* ---------- shareable URL ---------- */
/* Filters, sort and map view live in the query string; the open park stays in the #hash. A visitor's location is never written. */
var TYPES=["parks","monuments","historic","recreation","other"],urlReady=false,urlView=null;
// The tab and history entry name the chosen state; an open park card names the park instead.
function pageTitle(){return state.st?state.st+" | Find a park":"Find a park"}
function writeUrl(){
  if(!urlReady)return;
  if(!state.sel)document.title=pageTitle();
  var q=[],t=TYPES.filter(function(n,i){return state.groups[i]}),c=map.getCenter();
  if(t.length)q.push("type="+t.join(","));
  if(state.st)q.push("state="+encodeURIComponent(state.st).replace(/%20/g,"+"));
  if(state.trails)q.push("trails=1");
  if(state.hideClosed)q.push("open=1");
  if(state.vcAll)q.push("vc=1");
  if(!state.routes)q.push("routes=0");
  if(state.sort==="acres-desc"||state.sort==="acres-asc")q.push("sort="+state.sort);
  q.push("map="+map.getZoom().toFixed(2)+"/"+c.lat.toFixed(4)+"/"+c.lng.toFixed(4));
  try{history.replaceState(history.state,"",location.pathname+"?"+q.join("&")+location.hash)}catch(e){}
}
function readUrl(){
  var q=new URLSearchParams(location.search);
  (q.get("type")||"").split(",").forEach(function(n){var i=TYPES.indexOf(n);if(i<0)return;state.groups[i]=true;$("chips").querySelector('[data-g="'+i+'"]').setAttribute("aria-pressed","true")});
  var st=q.get("state");if(st&&[].some.call($("st").options,function(o){return o.value===st})){state.st=st;$("st").value=st}
  if(q.get("trails")==="1"){state.trails=true;$("trailChip").setAttribute("aria-pressed","true")}
  if(q.get("open")==="1"&&!snapStale()){state.hideClosed=true;$("openChip").setAttribute("aria-pressed","true")}
  if(q.get("routes")==="0"){state.routes=false;$("trRoutes").checked=false}
  var s=q.get("sort");if(s==="acres-desc"||s==="acres-asc"){state.sort=s;$("sort").value=s}
  var m=(q.get("map")||"").split("/").map(parseFloat);
  urlView={vc:q.get("vc")==="1",map:m.length===3&&m.every(isFinite)&&Math.abs(m[1])<=90?{zoom:m[0],center:[m[2],m[1]]}:null};
}
/* runs once the map is ready: visitor centers first, then the shared view so nothing moves it afterwards */
function restoreView(){
  if(urlView.vc){$("vcAll").checked=true;$("vcAll").dispatchEvent(new Event("change"));map.stop()}
  if(urlView.map)map.jumpTo(urlView.map);
  else if(state.st&&SB[state.st])map.fitBounds(SB[state.st],{padding:pad(40),duration:0,maxZoom:9});
}

var DIST={},meMarker=null,SORTNOTE={"acres-desc":" · largest first","acres-asc":" · smallest first","distance":" · nearest first"};
/* great-circle (haversine) distance in miles */
function miles(lat1,lng1,lat2,lng2){
  var r=Math.PI/180,dl=(lat2-lat1)*r,dg=(lng2-lng1)*r,
      x=Math.sin(dl/2)*Math.sin(dl/2)+Math.cos(lat1*r)*Math.cos(lat2*r)*Math.sin(dg/2)*Math.sin(dg/2);
  return 3958.7613*2*Math.atan2(Math.sqrt(x),Math.sqrt(1-x));
}
function fmtMi(d){return(d<10?d.toFixed(1):Math.round(d).toLocaleString("en-US"))+" mi"}
function sorter(){
  var s=state.sort,nm=function(a,b){return a[1].localeCompare(b[1])};
  if(s==="distance"&&state.loc)return function(a,b){return(DIST[a[0]]-DIST[b[0]])||nm(a,b)};
  if(s==="acres-desc"||s==="acres-asc"){
    var d=s==="acres-desc"?-1:1;
    /* units with no listed acreage always go last, in either direction; 0 means under 1 acre */
    return function(a,b){var x=a[4],y=b[4];if(x==null&&y==null)return nm(a,b);if(x==null)return 1;if(y==null)return-1;return((x-y)*d)||nm(a,b)};
  }
  return nm;
}
function setMsg(html,cls){var m=$("locMsg");m.innerHTML=html||"";m.className="locmsg"+(cls?" "+cls:"");m.hidden=!html}
function busy(on){state.locBusy=on;var b=$("nearMe");if(on)b.setAttribute("aria-busy","true");else b.removeAttribute("aria-busy")}
function setSort(v){
  if(v==="distance"&&!state.loc){
    /* distance needs a location: keep the current sort until we have one */
    state.prevSort=state.sort==="distance"?"name":state.sort;$("sort").value=state.prevSort;locate();return;
  }
  state.sort=v;$("sort").value=v;refreshList();
}
var LOCMSG={
  denied:["Location is blocked for this site.","Allow location in your browser's site settings, then try again."],
  unavailable:["Your location couldn't be determined.","Check that location services are turned on for your device, then try again."],
  timeout:["Finding your location took too long.","Try again, or move to a spot with a better signal."],
  unsupported:["This browser can't share your location.","Try a current version of Chrome, Edge, Firefox or Safari."],
  insecure:["Location only works on a secure (https) page.","Open this page over https to use Near me."]
};
function locFail(kind){
  busy(false);
  if(!state.loc&&state.sort==="distance"){state.sort=state.prevSort||"name";$("sort").value=state.sort;refreshList()}
  var m=LOCMSG[kind]||LOCMSG.unavailable,retry=(kind!=="unsupported"&&kind!=="insecure");
  setMsg("<b>"+m[0]+"</b> "+m[1]+" Units stay sorted by "+({"name":"name","acres-desc":"largest acreage","acres-asc":"smallest acreage"}[state.sort]||"name")+'.<div class="acts">'+
    (retry?'<button type="button" class="chip" data-loc="retry">Try again</button>':"")+
    '<button type="button" class="chip" data-loc="state">Choose a state instead</button></div>',"warn");
}
function locOk(pos){
  var c=pos.coords;
  if(!c||!isFinite(c.latitude)||!isFinite(c.longitude)){locFail("unavailable");return}
  busy(false);
  state.loc={lat:c.latitude,lng:c.longitude};DIST={};
  P.forEach(function(p){DIST[p[0]]=miles(c.latitude,c.longitude,p[3],p[2])});
  TF.forEach(function(f){var k=f.properties.c,g=f.geometry;(g.type==="LineString"?[g.coordinates]:g.coordinates).forEach(function(l){for(var i=0;i<l.length;i++){var d=miles(c.latitude,c.longitude,l[i][1],l[i][0]);if(d<DIST[k])DIST[k]=d}})});
  state.sort="distance";$("sort").value="distance";$("nearMe").setAttribute("aria-pressed","true");
  setMsg("<b>Showing units nearest you.</b> Distances are straight-line miles from you to each unit's map point"+(TF.length?" (for trails, the nearest point on the route)":"")+". Your location stays in this browser.","ok");
  if(state.sel&&ready)clearSel(true,false);
  showMe(true);refreshList();
}
function locate(){
  if(state.locBusy)return;
  if(!navigator.geolocation){locFail("unsupported");return}
  if(window.isSecureContext===false){locFail("insecure");return}
  busy(true);setMsg("Finding your location… your browser may ask for permission.","");
  var go=function(){navigator.geolocation.getCurrentPosition(locOk,function(e){locFail(e&&e.code===1?"denied":e&&e.code===3?"timeout":"unavailable")},{enableHighAccuracy:false,timeout:12000,maximumAge:300000})};
  /* if the browser already says "denied" there is no prompt to wait for, so explain straight away */
  try{navigator.permissions.query({name:"geolocation"}).then(function(r){if(r.state==="denied")locFail("denied");else go()},go)}catch(e){go()}
}
function locOff(){
  state.loc=null;DIST={};if(meMarker){meMarker.remove();meMarker=null}
  $("nearMe").setAttribute("aria-pressed","false");
  if(state.sort==="distance"){state.sort=state.prevSort||"name";$("sort").value=state.sort}
  setMsg("");refreshList();
}
/* blue dot for the visitor, and frame them together with their five nearest matching units */
function showMe(fit){
  if(!ready||!state.loc)return;
  var ll=[state.loc.lng,state.loc.lat];
  if(!meMarker){var el=document.createElement("div");el.className="me";el.setAttribute("aria-hidden","true");meMarker=new maplibregl.Marker({element:el}).setLngLat(ll).addTo(map)}
  else meMarker.setLngLat(ll);
  if(!fit)return;
  var near=P.filter(pass).sort(function(a,b){return DIST[a[0]]-DIST[b[0]]}).slice(0,5);
  var b=new maplibregl.LngLatBounds(ll,ll);near.forEach(function(p){b.extend([p[2],p[3]])});
  map.fitBounds(b,{padding:pad(50),duration:reduce?0:700,maxZoom:9});
}
/* ---------- trail routes ---------- */
/* Optional data: INLINE["trails.json"] is a GeoJSON FeatureCollection of LineString / MultiLineString features, each with properties.c = the unit code.
   Without it the page keeps its old behaviour (one representative pin per trail). add_trails.py builds and embeds the file. */
var TG=null,TF=[],TB={},TLEN={};
var TPAL=[["#b3341f","#1f6fb2","#7a3fa0","#c26a00","#16837a","#c2185b","#3d4fb5","#7b4a1e","#0087a8","#4f5b66"],
          ["#ff8a73","#6bb6ff","#c79bf0","#ffb454","#4fd1c1","#ff86b3","#9aa8ff","#d9a066","#5fd0f0","#aab6c2"]];
/* MapLibre needs a colour-typed result, so the palette lookup is wrapped in to-color; without it the trail layers are rejected and only the white casing draws */
function trCol(){return["to-color",["at",["to-number",["get","i"]],["literal",TPAL[isDark()?1:0]]]]}
function trW(a,b,c){return["interpolate",["linear"],["zoom"],3,a,8,b,12,c]}
function initTrails(){
  if(!TG||!TG.features)return;
  var by={};
  TG.features.forEach(function(f){
    var g=f.geometry,c=f.properties&&String(f.properties.c||"").toUpperCase();
    if(!g||!byCode[c]||!TRL[c]||(g.type!=="LineString"&&g.type!=="MultiLineString"))return;
    (by[c]=by[c]||[]).push(g);
  });
  var codes=Object.keys(by);if(!codes.length){TG=null;return}
  var cx={};
  codes.forEach(function(c){
    var x0=180,y0=90,x1=-180,y1=-90,len=0,sx=0,n=0;
    by[c].forEach(function(g){(g.type==="LineString"?[g.coordinates]:g.coordinates).forEach(function(l){
      for(var i=0;i<l.length;i++){var q=l[i];if(q[0]<x0)x0=q[0];if(q[0]>x1)x1=q[0];if(q[1]<y0)y0=q[1];if(q[1]>y1)y1=q[1];sx+=q[0];n++;
        if(i)len+=miles(l[i-1][1],l[i-1][0],q[1],q[0])}})});
    TB[c]=[[x0,y0],[x1,y1]];TLEN[c]=len;cx[c]=sx/n;
  });
  /* colours cycle west to east, so trails that sit next to each other on the map get different colours */
  codes.sort(function(a,b){return cx[a]-cx[b]});
  codes.forEach(function(c,i){
    var k=NST[c]?"s":NGT[c]?"g":"h";
    by[c].forEach(function(g){TF.push({type:"Feature",properties:{c:c,i:i%10,k:k,n:LBL[c]||byCode[c][1]},geometry:g})});
  });
  $("trRow").hidden=false;
  $("legend").insertAdjacentHTML("beforeend",'<div><span class="lg-t"></span>Trail route</div>');
}
function trData(){return fc(TF.filter(function(f){var c=f.properties.c;return state.routes&&!state.hid[c]&&pass(byCode[c])}))}
function syncTrails(){if(map&&map.getSource&&map.getSource("trails"))map.getSource("trails").setData(trData())}
/* the selected trail gets a gold halo and the others fade back */
function trailSel(c){
  if(!map||!map.getLayer("trl_s"))return;
  map.setFilter("trl_selhalo",["==",["get","c"],c||""]);
  var op=c?["case",["==",["get","c"],c],1,.4]:1;
  ["trl_s","trl_h","trl_g"].forEach(function(id){map.setPaintProperty(id,"line-opacity",op)});
}
function styleTrails(){
  if(!map||!map.getLayer("trl_s"))return;
  ["trl_s","trl_h","trl_g"].forEach(function(id){map.setPaintProperty(id,"line-color",trCol())});
  map.setPaintProperty("trl_case","line-color",MC.halo);map.setPaintProperty("trl_selhalo","line-color",css("--gold"));
  if(map.getLayer("trl_lbl")){map.setPaintProperty("trl_lbl","text-color",trCol());map.setPaintProperty("trl_lbl","text-halo-color",MC.halo)}
}
function addTrailLayers(){
  map.addSource("trails",{type:"geojson",data:trData()});
  var B="pins"+(TN-1),A=function(l){map.addLayer(l,B)},ln={"line-cap":"round","line-join":"round"};
  var col=function(extra){var p={"line-color":trCol(),"line-width":trW(1.8,3,4.4)};for(var k in extra)p[k]=extra[k];return p};
  A({id:"trl_hit",type:"line",source:"trails",layout:ln,paint:{"line-color":"#000000","line-width":16,"line-opacity":.01}});
  A({id:"trl_selhalo",type:"line",source:"trails",filter:["==",["get","c"],""],layout:ln,paint:{"line-color":css("--gold"),"line-width":trW(7,10,14),"line-opacity":.9}});
  A({id:"trl_case",type:"line",source:"trails",layout:ln,paint:{"line-color":MC.halo,"line-width":trW(3.4,5.2,7.4),"line-opacity":.85}});
  /* scenic trails are solid, historic trails dashed, the geologic trail dotted, so the three kinds read apart even in one colour */
  A({id:"trl_s",type:"line",source:"trails",filter:["==",["get","k"],"s"],layout:ln,paint:col()});
  A({id:"trl_h",type:"line",source:"trails",filter:["==",["get","k"],"h"],layout:{"line-cap":"butt","line-join":"round"},paint:col({"line-dasharray":[3,1.6]})});
  A({id:"trl_g",type:"line",source:"trails",filter:["==",["get","k"],"g"],layout:ln,paint:col({"line-dasharray":[.1,2.2]})});
  A({id:"trl_lbl",type:"symbol",source:"trails",minzoom:5,layout:{"symbol-placement":"line","symbol-spacing":380,"text-field":["get","n"],"text-font":["Noto Sans Regular"],"text-size":["interpolate",["linear"],["zoom"],5,10,10,13],"text-letter-spacing":.02},
    paint:{"text-color":trCol(),"text-halo-color":MC.halo,"text-halo-width":1.6}});
  map.on("mousemove","trl_hit",function(e){var f=e.features[0],p=f&&byCode[f.properties.c];if(!p)return;map.getCanvas().style.cursor="pointer";popup.setLngLat(e.lngLat).setHTML(esc(p[1])).addTo(map)});
  map.on("mouseleave","trl_hit",function(){map.getCanvas().style.cursor="";popup.remove()});
  map.on("click","trl_hit",function(e){var f=e.features[0];if(f)select(f.properties.c,true)});
}
/* ---------- visitor information (hours, closures, fees, alerts) ---------- */
/* Data: INLINE["visit.json"] = {asof:"YYYY-MM-DD", parks:{CODE:{a:[alerts],h:[hour sets],f:[entrance fees],p:[passes]}}}, built from the NPS API by add_visitor_info.py.
   It is a snapshot, so the card always shows how old it is and links to nps.gov for current conditions. */
var DAYS=["monday","tuesday","wednesday","thursday","friday","saturday","sunday"],DN=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"];
/* ---------- unit time zone ---------- */
/* Hours, closures and "today" have to be read in the unit's own time zone, not the visitor's.
   The zone is worked out from the unit's state and map point, so no extra data has to be embedded.
   States that straddle a zone line use a longitude (or latitude) cut-off; units that follow their own local rules are listed by code. */
var TZ_E="America/New_York",TZ_C="America/Chicago",TZ_M="America/Denver",TZ_P="America/Los_Angeles";
var TZ_STATE={"Alabama":TZ_C,"Alaska":"America/Anchorage","American Samoa":"Pacific/Pago_Pago","Arizona":"America/Phoenix","Arkansas":TZ_C,"California":TZ_P,"Colorado":TZ_M,"Connecticut":TZ_E,"Delaware":TZ_E,"District of Columbia":TZ_E,"Florida":TZ_E,"Georgia":TZ_E,"Guam":"Pacific/Guam","Hawaii":"Pacific/Honolulu","Idaho":TZ_M,"Illinois":TZ_C,"Indiana":TZ_E,"Iowa":TZ_C,"Kansas":TZ_C,"Kentucky":TZ_E,"Louisiana":TZ_C,"Maine":TZ_E,"Maryland":TZ_E,"Massachusetts":TZ_E,"Michigan":TZ_E,"Minnesota":TZ_C,"Mississippi":TZ_C,"Missouri":TZ_C,"Montana":TZ_M,"Nebraska":TZ_C,"Nevada":TZ_P,"New Hampshire":TZ_E,"New Jersey":TZ_E,"New Mexico":TZ_M,"New York":TZ_E,"North Carolina":TZ_E,"North Dakota":TZ_C,"Northern Mariana Islands":"Pacific/Guam","Ohio":TZ_E,"Oklahoma":TZ_C,"Oregon":TZ_P,"Pennsylvania":TZ_E,"Puerto Rico":"America/Puerto_Rico","Rhode Island":TZ_E,"South Carolina":TZ_E,"South Dakota":TZ_C,"Tennessee":TZ_E,"Texas":TZ_C,"U.S. Virgin Islands":"America/St_Thomas","Utah":TZ_M,"Vermont":TZ_E,"Virginia":TZ_E,"Washington":TZ_P,"West Virginia":TZ_E,"Wisconsin":TZ_C,"Wyoming":TZ_M};
var TZ_UNIT={CACH:TZ_M,NAVA:TZ_M,HUTR:TZ_M}; /* Navajo Nation units keep daylight saving time; the rest of Arizona does not */
function zoneOf(p){
  var u=TZ_UNIT[p[0].toUpperCase()];if(u)return u;
  var s=p[6],x=p[2],y=p[3],z=TZ_STATE[s];if(!z)return null;
  if(s==="Florida"&&x<-85)return TZ_C;
  if(s==="Indiana"&&x<-86.5&&(y>40.9||y<38.5))return TZ_C;
  if(s==="Kentucky"&&x<-85.9)return TZ_C;
  if(s==="Tennessee"&&x<-85.6)return TZ_C;
  if(s==="Texas"&&x<-104.5)return TZ_M;
  if(s==="Nebraska"&&x<-102)return TZ_M;
  if(s==="South Dakota"&&x<-101)return TZ_M;
  if(s==="North Dakota"&&x<-102&&y<47.3)return TZ_M; /* southwest only: Fort Union, farther west, is Central */
  if(s==="Idaho"&&y>45.4&&x<-115)return TZ_P;
  return z;
}
/* the current date, weekday (0 = Monday) and clock in a time zone; an unknown zone falls back to the visitor's own clock */
var ZFMT={};
function nowIn(tz){
  var d=new Date(),o={iso:"",day:0,clock:""};
  try{
    if(!tz)throw 0;
    var f=ZFMT[tz]||(ZFMT[tz]=new Intl.DateTimeFormat("en-US",{timeZone:tz,year:"numeric",month:"2-digit",day:"2-digit",weekday:"short",hour:"numeric",minute:"2-digit",timeZoneName:"short"})),q={};
    f.formatToParts(d).forEach(function(t){q[t.type]=t.value});
    var wd=DN.indexOf(q.weekday);if(wd<0||!q.year||!q.month||!q.day)throw 0;
    o.iso=q.year+"-"+q.month+"-"+q.day;o.day=wd;
    o.clock=q.hour+":"+q.minute+(q.dayPeriod?" "+q.dayPeriod:"")+(q.timeZoneName?" "+q.timeZoneName:"");
  }catch(e){
    o.iso=d.getFullYear()+"-"+("0"+(d.getMonth()+1)).slice(-2)+"-"+("0"+d.getDate()).slice(-2);o.day=(d.getDay()+6)%7;o.clock="";
  }
  return o;
}
function dparts(s){var m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||"");return m?Date.UTC(+m[1],+m[2]-1,+m[3]):null}
function fmtD(s,noYear){var t=dparts(s);if(t==null)return esc(s||"");var o={month:"short",day:"numeric",timeZone:"UTC"};if(!noYear)o.year="numeric";return new Date(t).toLocaleDateString("en-US",o)}
function ageDays(s){var t=dparts(s);if(t==null)return null;var n=new Date();return Math.round((Date.UTC(n.getUTCFullYear(),n.getUTCMonth(),n.getUTCDate())-t)/864e5)}
function hoursRows(w){
  var rows=[],i=0;w=w||{};
  while(i<7){var v=w[DAYS[i]];if(v==null||v===""){i++;continue}var j=i;while(j+1<7&&w[DAYS[j+1]]===v)j++;rows.push('<tr><th scope="row">'+(i===j?DN[i]:DN[i]+"–"+DN[j])+"</th><td>"+esc(v)+"</td></tr>");i=j+1}
  return rows.length?'<table class="hrs"><tbody>'+rows.join("")+"</tbody></table>":"";
}
function allClosed(w){var any=false;for(var k in w){if(!w[k])continue;any=true;if(!/^closed$/i.test(String(w[k]).trim()))return false}return any}
function dRange(s,e){if(s&&e&&s!==e)return(s.slice(0,4)===e.slice(0,4)?fmtD(s,true):fmtD(s))+" – "+fmtD(e);return fmtD(s||e)}
function money(c){var n=parseFloat(c);if(isNaN(n))return esc(c==null?"":c);return n===0?"Free":"$"+(n%1?n.toFixed(2):n)}
/* only http(s) links are used; nps.gov addresses are upgraded to https (the site redirects anyway), other hosts are left as given */
function extUrl(u){u=u||"";return/^https?:\/\//i.test(u)?u.replace(/^http:\/\/((?:[a-z0-9-]+\.)*nps\.gov)(?=[\/?#]|$)/i,"https://$1"):""}
function hostOf(u){var m=/^https?:\/\/([^\/?#]+)/i.exec(u);return m?m[1].replace(/^www\./i,"").toLowerCase():""}
function npsUrl(u){return/^https:\/\/([a-z0-9-]+\.)*nps\.gov\//i.test(u||"")?u:""}
/* Returns {sum, secs}: the short summary at the top of the card, and the collapsible detail sections below it. */
function sec(title,body){return'<details class="sec vi"><summary>'+title+"</summary>"+body+"</details>"}
/* One line on whether the unit is open today, using only what the snapshot says */
function openToday(hs,today,di){
  var day=DAYS[di],closed=[],changed=false,vals=[];
  hs.forEach(function(o){
    var v=(o.w||{})[day];
    (o.x||[]).forEach(function(x){if((!x.s||x.s<=today)&&(!x.e||x.e>=today)){if(allClosed(x.w))closed.push(x.n||o.n||"Closure");else if(x.w&&x.w[day])v=x.w[day];changed=true}});
    if(v)vals.push(String(v).trim())});
  if(closed.length)return hs.length>1?"Some areas closed (see hours)":"Closed";
  if(!vals.length)return"Not listed";
  if(vals.every(function(v){return/^closed$/i.test(v)}))return"Closed";
  if(hs.length>1)return"Varies by area (see hours)";
  return vals[0]+(changed?" (changed hours)":"");
}
function feeSummary(fe){
  if(!fe.length)return"None listed";
  var find=function(t){return fe.filter(function(f){return f.t===t})[0]},car=find("Entrance - Private Vehicle"),one=find("Entrance - Per Person");
  var out=[];if(car)out.push(money(car.c)+" per vehicle");if(one)out.push(money(one.c)+" per person");
  if(!out.length)return"See Fees and passes";
  return out.join(", ")+(find("Nonresident")?" (nonresident fees may apply)":"");
}
function visitHtml(code){
  var V=INLINE["visit.json"],link='<p class="more"><a href="https://www.nps.gov/'+code.toLowerCase()+'/index.htm" target="_blank" rel="noopener">Check nps.gov for current conditions<span class=sr> (opens in a new tab)</span></a></p>';
  if(!V||!V.parks)return{sum:'<p class="na">Hours, entrance fees and alerts are not included in this version of the page.</p>',secs:link};
  var age=ageDays(V.asof),snap,stale=true;
  if(age==null)snap="The date of this NPS data snapshot is unknown. Verify details on nps.gov before you travel.";
  else if(age>30)snap="Out of date: this NPS snapshot is "+age+" days old (taken "+fmtD(V.asof)+"). Verify on nps.gov before you travel.";
  else if(age>7)snap="NPS snapshot from "+fmtD(V.asof)+", "+age+" days ago. Alerts may have changed.";
  else{snap="NPS data as of "+fmtD(V.asof)+".";stale=false}
  var head='<p class="snap'+(stale?" stale":"")+'">'+snap+"</p>",r=V.parks[code];
  if(!r)return{sum:head+'<p class="na">The NPS has no hours, fee or alert information for this unit in this snapshot.</p>',secs:link};
  var loc=nowIn(zoneOf(byCode[code])),today=loc.iso,h="",secs="";
  /* alerts */
  var al=(r.a||[]).slice(),isBad=function(a){return/closure|danger/i.test(a.c||"")};
  al.sort(function(a,b){return isBad(b)-isBad(a)});
  var fresh=al.filter(function(a){return!oldAlert(a)}),old=al.filter(oldAlert),urgent=fresh.filter(isBad);
  if(!al.length)h+='<p class="na">No alerts were listed in this snapshot.</p>';
  var alertList=function(list){return"<ul>"+list.map(function(a){
    var cl=/closure|danger/i.test(a.c||"")?"bad":/caution/i.test(a.c||"")?"warn":"info",u=npsUrl(a.u);
    return'<li class="al '+cl+'"><span class="cat">'+esc(a.c||"Alert")+'</span><br><span class="t">'+esc(a.t||"")+"</span>"+(a.d?"<p>"+esc(a.d)+"</p>":"")+
      '<span class="sub">'+(a.l?"Updated "+fmtD(a.l)+(agoText(a.l)?" ("+agoText(a.l)+")":"")+(u?" · ":""):"")+(u?'<a href="'+esc(u)+'" target="_blank" rel="noopener">Details on nps.gov<span class=sr> (opens in a new tab)</span></a>':"")+"</span></li>"}).join("")+"</ul>"};
  if(al.length){
    h+=fresh.length?alertList(fresh):'<p class="na">No alerts dated within the past year.</p>';
    if(old.length)h+='<details class="oldal"><summary>'+old.length+(old.length===1?" alert":" alerts")+" over a year old (may still apply)</summary>"+alertList(old)+"</details>";
  }
  secs+=sec("Alerts ("+al.length+")",h);h="";
  /* standard hours */
  var hs=r.h||[];
  var hb=hs.map(function(o){
    var t=hoursRows(o.w);if(!t&&!o.d)return"";
    return(hs.length>1&&o.n?'<p class="sub"><b>'+esc(o.n)+"</b></p>":"")+(o.d?"<p>"+esc(o.d)+"</p>":"")+t}).join("");
  h+=hb||'<p class="na">The NPS does not list operating hours for this unit.</p>';
  /* seasonal closures and changed hours = the NPS "exceptions" */
  var ex=[],ended=0;
  hs.forEach(function(o){(o.x||[]).forEach(function(x){if(x.e&&x.e<today)ended++;else ex.push(x)})});
  ex.sort(function(a,b){return(a.s||"")<(b.s||"")?-1:1});
  h+="<h3>Seasonal closures and changed hours</h3>";
  if(!ex.length)h+='<p class="na">'+(ended?"No current or upcoming closures are listed ("+ended+" earlier "+(ended===1?"entry has":"entries have")+" ended).":"None are listed for this unit.")+"</p>";
  else h+="<ul>"+ex.map(function(x){
    var closed=allClosed(x.w),now=(!x.s||x.s<=today)&&(!x.e||x.e>=today),rows=closed?"":hoursRows(x.w);
    return"<li><p><b>"+esc(x.n||(closed?"Closure":"Changed hours"))+'</b><span class="st'+(closed?" bad":"")+'">'+(closed?"Closed":"Different hours")+"</span>"+(now?'<span class="st">In effect now</span>':"")+'<br><span class="sub">'+
      dRange(x.s,x.e)+"</span></p>"+rows+"</li>"}).join("")+"</ul>";
  secs+=sec("Hours and closures",h);h="";
  /* fees and passes */
  var fe=r.f||[],ps=r.p||[];
  var fl=function(a){return a.map(function(f){return'<div class="fee"><span><b>'+esc(f.t||"")+"</b>"+(f.d?'<br><span class="sub">'+esc(f.d)+"</span>":"")+'</span><span class="amt">'+money(f.c)+"</span></div>"}).join("")};
  h+=fe.length?fl(fe):'<p class="na">The NPS lists no entrance fee for this unit. Many units are free, so confirm on nps.gov.</p>';
  if(ps.length)h+="<h3>Passes</h3>"+fl(ps);
  secs+=sec("Fees and passes",h);
  var sum=head+'<dl class="kv"><dt>'+(stale?"Hours, per snapshot":"Today")+"</dt><dd>"+esc(openToday(hs,today,loc.day))+"</dd>"+(loc.clock?"<dt>Local time</dt><dd>"+esc(DN[loc.day]+" "+loc.clock)+"</dd>":"")+"<dt>Entrance fee</dt><dd>"+feeSummary(fe)+"</dd></dl>";
  if(urgent.length)sum+='<ul>'+urgent.slice(0,3).map(function(a){return'<li class="al bad"><span class="cat">'+esc(a.c)+'</span><br><span class="t">'+esc(a.t||"")+"</span></li>"}).join("")+"</ul>"+(urgent.length>3?'<p class="sub">'+(urgent.length-3)+" more under Alerts.</p>":"");
  return{sum:sum,secs:secs+link};
}
/* ---------- clear filters ---------- */
function activeFilters(){var n=0;for(var g in state.groups){if(state.groups[g])n++}return n+(state.st?1:0)+(state.trails?1:0)+(state.vcAll?1:0)+(state.hideClosed?1:0)}
function describeFilters(){
  var out=[];Object.keys(state.groups).filter(function(g){return state.groups[g]}).sort().forEach(function(g){out.push(SHORT[g])});
  if(state.trails)out.push("Trails");if(state.hideClosed)out.push("Hide closed");if(state.st)out.push(state.st);return out.join(" + ");
}
function syncClear(){
  var n=activeFilters(),b=$("fbar");if(!b)return;
  $("fcount").textContent=n?n+(n===1?" filter active":" filters active"):"";
  b.hidden=!n;
}
/* the empty message depends on why the list is empty: nothing matches anywhere, or matches exist but are off-screen */
function emptyHtml(){
  var total=P.filter(pass).length,btn=activeFilters()?'<button type="button" class="clr" data-clear="1">Clear filters</button>':"";
  if(!total)return'<li class="empty"><p>No units match '+esc(describeFilters())+'.</p><p>Remove a filter, or clear them all to see every unit.</p>'+btn+'</li>';
  return'<li class="empty"><p>No matching units in this map view.</p><p>Zoom out or move the map'+(filtering()?", or clear the filters":"")+'.</p>'+btn+'</li>';
}
function clearFilters(){
  state.groups={};state.st="";state.trails=false;state.hideClosed=false;
  $("openChip").setAttribute("aria-pressed","false");
  $("chips").querySelectorAll(".chip").forEach(function(b){b.setAttribute("aria-pressed","false")});
  $("trailChip").setAttribute("aria-pressed","false");
  $("st").value="";
  var vc=$("vcAll");if(vc.checked){vc.checked=false;vc.dispatchEvent(new Event("change"))}
  state.vcAll=false;
  $("q").value="";$("ac").hidden=true;$("q").setAttribute("aria-expanded","false");
  if(state.sel&&ready)clearSel(true,false);
  applyFilters(true);syncClear();
  focusState(false);
}
function applyFilters(fit){
  if(!ready){refreshList();return}
  map.getSource("parks").setData({type:"FeatureCollection",features:feats()});
  if(fit){
    if(state.st&&SB[state.st]){map.fitBounds(SB[state.st],{padding:pad(40),duration:reduce?0:700,maxZoom:9})}
    else map.fitBounds([[-126,23.5],[-65.5,50]],{padding:pad(20),duration:reduce?0:700});
  }
  syncTrails();refreshList();updateCities();
}

/* ---------- selection ---------- */
/* history: opening a park pushes one entry (marked pushed:true); switching parks replaces it, so one Back always closes the card.
   A deep link has no pushed entry of ours behind it, so closing there just cleans the URL instead of leaving the app. */
function urlOpen(code,wasSel){
  var h="#"+code.toLowerCase();if(location.hash.toLowerCase()===h)return;
  try{if(wasSel)history.replaceState(history.state,"",h);else history.pushState({pushed:true},"",h)}catch(e){}
}
function urlClose(){
  try{
    if(history.state&&history.state.pushed)history.back();
    else if(location.hash)history.replaceState(null,"",location.pathname+location.search);
  }catch(e){}
}
function syncFromUrl(){
  if(!ready)return;
  var h=location.hash.slice(1).toUpperCase();
  if(byCode[h]){if(state.sel!==h)select(h,true,true)}
  else if(state.sel)clearSel(false,true);
  writeUrl();
}
function focusItem(c){
  var b=$("list").querySelector('button[data-c="'+c+'"]')||$("q");
  try{b.focus()}catch(e){}
}
function closeSel(){var c=state.sel;if(!c)return;clearSel(true,true);focusItem(c)}
function clearSel(push,restore){
  document.title=pageTitle();
  state.sel=null;trailSel(null);$("card").hidden=true;$("listView").style.display="flex";$("sheet").classList.remove("viewing");
  map.getSource("sel").setData({type:"FeatureCollection",features:[]});
  map.getSource("extent").setData({type:"FeatureCollection",features:[]});
  vcMarkers.forEach(function(m){m.remove()});vcMarkers=[];
  if(push)urlClose();
  if(restore&&state.prev)map.easeTo({center:state.prev.c,zoom:state.prev.z,duration:reduce?0:600});
  state.prev=null;
  refreshList();
}
function vcDetail(v){
  var x=v[6]||{};if(!x.d&&!x.r&&!x.p&&!x.e&&!x.a&&!x.s&&!extUrl(x.u))return"";
  var h='<details class="vcd"><summary>Details</summary>';
  if(v[4])h+="<p><b>Hours</b> "+esc(v[4])+"</p>";
  if(x.d)h+="<p>"+esc(x.d)+"</p>";
  if(x.a)h+='<ul class="tags">'+x.a.map(function(a){return"<li>"+esc(a)+"</li>"}).join("")+"</ul>";
  if(x.s)h+="<p><b>Passport stamp</b> "+esc(x.s)+"</p>";
  if(x.r)h+="<p><b>Getting there</b> "+esc(x.r)+"</p>";
  if(x.p)h+='<p><b>Phone</b> <a href="tel:'+telNum(x.p)+'">'+esc(x.p)+"</a></p>";
  if(x.e)h+='<p><b>Email</b> <a href="mailto:'+esc(x.e)+'">'+esc(x.e)+"</a></p>";
  var vu=extUrl(x.u);
  /* most links are nps.gov pages, but some visitor centers are run by partners, so name the real site */
  if(vu)h+='<p><a href="'+esc(vu)+'" target="_blank" rel="noopener">'+(npsUrl(vu)?"Visitor center page on nps.gov":"Visitor center website ("+esc(hostOf(vu))+")")+"<span class=sr> (opens in a new tab)</span></a></p>";
  return h+"</details>";
}
/* The card opens with the unit's photo and the sign plate sits over its lower edge. With no photo, or if it fails to load, the plate stands alone.
   INFO[code] = [description, photo URL, photo description, photo credit]. The credit stays visible under the plate. */
function leadOpen(code){
  var i=INFO[code];
  if(!i||!i[1])return'<div class="lead">';
  return'<div class="lead photo"><figure class="hero"><img loading="lazy" referrerpolicy="no-referrer" src="'+esc(i[1])+'" alt="'+esc(i[2]||"")+'" onerror="var l=this.closest(\'.lead\');l.className=\'lead\';l.querySelectorAll(\'figure,.cap\').forEach(function(n){n.hidden=true})"></figure>';
}
function leadClose(code){var i=INFO[code];return(i&&i[1]&&i[3]?'<p class="cap">Photo: '+esc(i[3])+"</p>":"")+"</div>"}
/* A link to just the park: filters and map position are left out. Touch devices get the share sheet, others copy. */
function shareUnit(btn,p){
  var url=location.href.split(/[?#]/)[0]+"#"+p[0].toLowerCase();
  var done=function(msg){btn.textContent=msg;liveRegion().textContent=msg};
  var copy=function(){
    var fail=function(){
      var i=document.createElement("input");i.className="linkbox";i.readOnly=true;i.value=url;i.setAttribute("aria-label","Link to this park");
      btn.replaceWith(i);i.focus();i.select();
    };
    try{navigator.clipboard.writeText(url).then(function(){done("Link copied");setTimeout(function(){btn.textContent="Copy link"},2500)},fail)}catch(e){fail()}
  };
  if(navigator.share&&matchMedia("(pointer:coarse)").matches)navigator.share({title:p[1],url:url}).catch(function(e){if(e.name!=="AbortError")copy()});
  else copy();
}
/* Directions go to the first visitor center not marked closed, else the park's map point. Trails have no single destination. */
function directionsLink(p,vcs){
  if(TRL[p[0]])return"";
  var v=vcs.filter(function(x){return!vcName(x)[1]})[0],ll=v?v[2]+","+v[1]:p[3]+","+p[2];
  return'<a class="chip dir" href="https://www.google.com/maps/dir/?api=1&amp;destination='+ll+'" target="_blank" rel="noopener">Get directions<span class=sr> (opens in a new tab)</span></a>';
}
function select(code,fly,fromUrl){
  var p=byCode[code];if(!p||!ready)return;
  var wasSel=!!state.sel;if(!wasSel)state.prev={c:map.getCenter(),z:map.getZoom()};
  state.sel=code;
  if(TB[code]&&state.hid[code]){delete state.hid[code];syncTrails()}
  trailSel(TB[code]?code:null);
  popup.remove();
  var poly=PB[code],ac=p[4]||0,z=TRL[code]||ZM[code]||(ac>1e6?6.2:ac>2e5?7.2:ac>2e4?8.6:ac>1e3?9.5:ac>60?11.5:13);z=Math.max(z,TMIN[tierOf(p)]);
  map.getSource("sel").setData({type:"FeatureCollection",features:TB[code]?[]:[{type:"Feature",properties:{},geometry:{type:"Point",coordinates:[p[2],p[3]]}}]});
  map.getSource("extent").setData({type:"FeatureCollection",features:[{type:"Feature",properties:{},geometry:{type:"Polygon",coordinates:[circle(p[2],p[3],Math.max(ac,1),72)]}}].slice(0,ac&&!poly?1:0)});
  vcMarkers.forEach(function(m){m.remove()});vcMarkers=[];
  var vcs=vcFor(code);
  vcs.forEach(function(v){
    var b=document.createElement("button");var nm=vcName(v);b.className=nm[1]?"vm shut":"vm";var lb=nm[0]+(nm[1]?" ("+nm[1].toLowerCase()+")":"");b.setAttribute("aria-label",lb);b.title=lb;
    b.addEventListener("click",function(e){e.stopPropagation();map.flyTo({center:[v[1],v[2]],zoom:13,duration:reduce?0:700})});
    vcMarkers.push(new maplibregl.Marker({element:b}).setLngLat([v[1],v[2]]).addTo(map));
  });
  if(fly){
    var pts=[[p[2],p[3]]].concat(vcs.map(function(v){return[v[1],v[2]]}));
    if(TB[code])map.fitBounds(TB[code],{padding:pad(60),maxZoom:9,duration:reduce?0:800});
    else if(vcs.length){var bb=new maplibregl.LngLatBounds(pts[0],pts[0]);pts.forEach(function(q){bb.extend(q)});map.fitBounds(bb,{padding:pad(70),maxZoom:z+1,duration:reduce?0:800})}
    else if(poly)map.fitBounds(poly,{padding:pad(70),maxZoom:10,duration:reduce?0:800});
    else map.flyTo({center:[p[2],p[3]],zoom:z,padding:pad(0),duration:reduce?0:800});
  }
  var c=$("card"),vi=visitHtml(code);
  c.innerHTML='<button class="back" id="back">&larr; Back to list</button>'+
   leadOpen(code)+'<div class="plate"><div class="des">'+shapeSvg(p[5],16)+"<span>"+esc(TRL[code]?(NST[code]?"National Scenic Trail":NGT[code]?"National Geologic Trail":"National Historic Trail"):(desig(p)||GN[p[5]]))+"</span></div><h2>"+esc(p[1])+"</h2></div>"+leadClose(code)+
    '<section class="vi" aria-label="Visit summary">'+vi.sum+'</section>'+'<dl class="kv"><dt>Location</dt><dd>'+esc(stl(p))+'</dd>'+(p[4]==null&&TRL[code]?'':'<dt>Area</dt><dd>'+acres(p[4])+'</dd>')+(TB[code]?'<dt>Route length</dt><dd>about '+fmt(Math.round(TLEN[code]/10)*10)+' miles</dd>':'')+'<dt>Code</dt><dd>'+p[0]+'</dd></dl>'+
    '<div class="cardacts"><a class="btn" href="https://www.nps.gov/'+p[0].toLowerCase()+'/index.htm" target="_blank" rel="noopener">Plan your visit<span class=sr> (opens in a new tab)</span></a>'+
    '<button type="button" class="chip copy" id="copyLink">Copy link</button>'+
    directionsLink(p,vcs)+'</div>'+
   (INFO[code]&&INFO[code][0]?'<p class="desc">'+esc(INFO[code][0])+'</p>':'')+
    (vcs.length?sec("Visitor centers ("+vcs.length+")",'<ul class="vcl">'+vcs.map(function(v,i){return'<li><button data-v="'+i+'"><i></i><span>'+vcLabel(v)+(v[3]?'<br><span class="meta">'+esc(v[3])+(v[5]?" · Passport stamp":"")+"</span>":(v[5]?'<br><span class="meta">Passport stamp</span>':""))+"</span></button>"+vcDetail(v)+"</li>"}).join("")+"</ul>"):'<p class="note">No visitor center locations are listed for this unit.</p>')+
   (TB[code]?'<p class="note">The colored line is this trail\'s designated route from NPS data, simplified for the web, so it is approximate. The trail crosses '+(1+(p[7]||[]).length)+(p[7]?' states':' state')+'.</p><button type="button" class="chip" id="trToggle" aria-pressed="'+!!(state.routes&&!state.hid[code])+'">Show route on map</button>':TRL[code]?'<p class="note">This pin marks one representative point on a long trail, not its start or end. The route crosses '+(1+(p[7]||[]).length)+(p[7]?' states':' state')+'.</p>':poly?'<p class="note">'+esc(outlineNote(p))+' It is not a legal survey.</p>':ac?'<p class="note">The dashed green circle shows this unit\'s area to scale. It is not the legal boundary.</p>':'')+vi.secs;
  if(mob()&&$("sheet").dataset.sheet==="min")sheet("mid");
  document.title=p[1]+" | Find a park";
  c.hidden=false;$("listView").style.display="none";$("sheet").classList.add("viewing");c.scrollTop=0;
  $("back").onclick=closeSel;
  $("copyLink").onclick=function(){shareUnit(this,p)};
  var tt=$("trToggle");if(tt)tt.onclick=function(){
    // Showing a route while routes are off for the whole map turns them back on, so the button does what it says.
    var on=!state.routes||!!state.hid[code];if(on)delete state.hid[code];else state.hid[code]=1;
    if(on&&!state.routes){state.routes=true;$("trRoutes").checked=true;writeUrl()}
    this.setAttribute("aria-pressed",on);syncTrails()};
  c.querySelectorAll("[data-v]").forEach(function(b){b.onclick=function(){var v=vcs[+b.dataset.v];map.flyTo({center:[v[1],v[2]],zoom:13,duration:reduce?0:700})}});
  if(!fromUrl){urlOpen(code,wasSel);try{$("back").focus({preventScroll:true})}catch(e){}}
}

/* ---------- search ---------- */
var STC={al:"alabama",ak:"alaska",as:"american samoa",az:"arizona",ar:"arkansas",ca:"california",co:"colorado",ct:"connecticut",de:"delaware",dc:"district of columbia",fl:"florida",ga:"georgia",gu:"guam",hi:"hawaii",id:"idaho",il:"illinois",in:"indiana",ia:"iowa",ks:"kansas",ky:"kentucky",la:"louisiana",me:"maine",md:"maryland",ma:"massachusetts",mi:"michigan",mn:"minnesota",ms:"mississippi",mo:"missouri",mt:"montana",ne:"nebraska",nv:"nevada",nh:"new hampshire",nj:"new jersey",nm:"new mexico",ny:"new york",nc:"north carolina",nd:"north dakota",mp:"northern mariana islands",oh:"ohio",ok:"oklahoma",or:"oregon",pa:"pennsylvania",pr:"puerto rico",ri:"rhode island",sc:"south carolina",sd:"south dakota",tn:"tennessee",tx:"texas",ut:"utah",vt:"vermont",va:"virginia",vi:"us virgin islands",wa:"washington",wv:"west virginia",wi:"wisconsin",wy:"wyoming"};
var ABBR={np:"national park",nm:"national monument",nhp:"national historical park",nhs:"national historic site",nra:"national recreation area",nmem:"national memorial",nb:"national battlefield",nmp:"national military park",ns:"national seashore",nl:"national lakeshore",npres:"national preserve",nht:"national historic trail",nst:"national scenic trail"};
var ALIAS={mt:"mount",ft:"fort",st:"saint"},SKIP={"in":1,"of":1,"the":1,"and":1},SIDX={};
/* lower case, no accents or okina, punctuation as spaces */
function norm(s){return String(s).normalize("NFD").replace(/[\u0300-\u036f\u02bb\u02bc\u2018\u2019'.]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim()}
function doc(p){
  if(!SIDX[p[0]]){var n=norm(p[1]),k=norm(kind(p)),s=norm([p[6]].concat(p[7]||[]).join(" , "));
    SIDX[p[0]]={n:n,k:k,st:[p[6]].concat(p[7]||[]).map(norm),w:(n+" "+k+" "+s).split(" ")}}
  return SIDX[p[0]];
}
/* true when a and b differ by at most max edits (a swapped pair of letters counts as one) */
function near(a,b,max){
  if(Math.abs(a.length-b.length)>max)return false;
  var prev2,prev=[],cur,i,j;for(j=0;j<=b.length;j++)prev[j]=j;
  for(i=1;i<=a.length;i++){cur=[i];for(j=1;j<=b.length;j++){
      cur[j]=Math.min(prev[j]+1,cur[j-1]+1,prev[j-1]+(a[i-1]===b[j-1]?0:1));
      if(i>1&&j>1&&a[i-1]===b[j-2]&&a[i-2]===b[j-1])cur[j]=Math.min(cur[j],prev2[j-2]+1)}
    prev2=prev;prev=cur}
  return prev[b.length]<=max;
}
/* lower is better; -1 means no match */
function tokenScore(t,d,fuzzy){
  if(d.w.indexOf(t)>-1||(t.length>3&&t.slice(-1)==="s"&&d.w.indexOf(t.slice(0,-1))>-1))return 0;
  if(ABBR[t]&&(d.k===ABBR[t]||d.k.indexOf(ABBR[t]+" ")===0))return 1;
  if(STC[t]&&d.st.indexOf(STC[t])>-1)return 1;
  if(ALIAS[t]&&d.w.indexOf(ALIAS[t])>-1)return 1;
  if(d.w.some(function(w){return w.indexOf(t)===0}))return 2;
  if(t.length>2&&d.n.indexOf(t)>-1)return 3;
  if(fuzzy&&t.length>3){var max=t.length>7?2:1;if(d.w.some(function(w){return near(t,w,max)||(w.length>t.length&&near(t,w.slice(0,t.length),max))}))return 6}
  return-1;
}
/* every word typed has to match something; typo matching is used only when nothing matches as typed */
function search(q,list){
  var nq=norm(q),tk=nq.split(" ").filter(function(t){return t&&!(SKIP[t]&&nq!==t)});
  if(!tk.length)return[];
  var run=function(fuzzy){var out=[];list.forEach(function(p){
    var d=doc(p),sum=0;
    if(p[0].toLowerCase()===nq)sum=-100;
    else{for(var i=0;i<tk.length;i++){var s=tokenScore(tk[i],d,fuzzy);if(s<0)return;sum+=s}
      if(d.n.indexOf(nq)===0)sum-=20;else if(d.n.indexOf(nq)>-1)sum-=10;
      if(STC[nq]&&d.st.indexOf(STC[nq])>-1)sum-=40}
    out.push([sum,p[5]===0?0:1,p])});return out};
  var r=run(false);if(!r.length)r=run(true);
  return r.sort(function(a,b){return a[0]-b[0]||a[1]-b[1]||a[2][1].localeCompare(b[2][1])}).map(function(x){return x[2]});
}
var acItems=[],acIdx=-1;
// Escape a name and mark the parts of it that the typed words match (at the start of a word where possible).
function hl(name,q){
  /* fold the name the way norm() does, remembering which original character each folded one came from */
  var lo="",at0=[],rg=[];
  for(var k=0;k<name.length;k++){
    var f=name.charAt(k).normalize("NFD").replace(/[\u0300-\u036f\u02bb\u02bc\u2018\u2019'.]/g,"").toLowerCase();
    for(var j=0;j<f.length;j++){lo+=f.charAt(j);at0.push(k)}
  }
  norm(q).split(" ").forEach(function(t){
    if(!t)return;var i=lo.indexOf(t),w=-1;
    for(;i>-1;i=lo.indexOf(t,i+1)){if(!i||!/[a-z0-9]/.test(lo.charAt(i-1))){w=i;break}}
    if(w<0)w=lo.indexOf(t);
    if(w>-1)rg.push([at0[w],at0[w+t.length-1]+1]);
  });
  rg.sort(function(a,b){return a[0]-b[0]});
  var out="",at=0;
  rg.forEach(function(r){if(r[1]<=at)return;var s=Math.max(r[0],at);out+=esc(name.slice(at,s))+"<mark>"+esc(name.slice(s,r[1]))+"</mark>";at=r[1]});
  return out+esc(name.slice(at));
}
function showAc(){
  var q=$("q").value.trim().toLowerCase(),ul=$("ac");
  if(!q){ul.hidden=true;$("q").setAttribute("aria-expanded","false");$("q").removeAttribute("aria-activedescendant");return}
  acItems=search(q,P.filter(pass)).slice(0,8);
  acIdx=acItems.length?0:-1;var hidden=!acItems.length&&activeFilters()&&search(q,P).length>0;
  ul.innerHTML=acItems.length?acItems.map(function(p,i){return'<li role="option" id="ao'+i+'" data-i="'+i+'" aria-selected="'+(i===0)+'">'+hl(p[1],q)+"<small>"+esc(kind(p))+" · "+esc(stl(p))+"</small></li>"}).join(""):'<li role="option" aria-selected="false">'+(hidden?"No matches with the current filters. Clear filters to search all units.":"No matching units")+'</li>';
  ul.hidden=false;$("q").setAttribute("aria-expanded","true");
  if(acItems.length)$("q").setAttribute("aria-activedescendant","ao0");else $("q").removeAttribute("aria-activedescendant");
}
function pickAc(i){var p=acItems[i];if(!p)return;$("ac").hidden=true;$("q").removeAttribute("aria-activedescendant");$("q").value=p[1];$("q").setAttribute("aria-expanded","false");select(p[0],true)}

/* ---------- mobile sheet ---------- */
var SH=["min","mid","max"];
var MB={min:"calc(112px + env(safe-area-inset-bottom,0px))",mid:"50%",max:"88%"};
function mob(){return matchMedia("(max-width:760px)").matches}
function pad(n){return mob()?{top:n,left:n,right:n,bottom:n+Math.round(innerHeight*.42)}:n}
function sheet(v){var a=$("sheet");if(!a)return;if(typeof v==="number")v=SH[Math.max(0,Math.min(2,v))];a.dataset.sheet=v;var hb=$("handle");if(hb)hb.setAttribute("aria-label","Park list: "+{min:"collapsed",mid:"half height",max:"full height"}[v]+". Press to change size.");var mw=$("mapwrap");if(mw){mw.dataset.sheet=v;mw.style.setProperty("--mapb",MB[v])}}
// On phones the state menu is hidden until the sheet is fully open: open it for "choose a state", otherwise focus the search box.
function focusState(open){var s=$("st");if(!s.offsetParent){if(!open){$("q").focus();return}sheet("max")}s.focus()}
function sheetStep(d){sheet(SH.indexOf($("sheet").dataset.sheet)+d)}
function initSheet(){
  var h=$("handle"),y0=null,moved=false;
  sheet($("sheet").dataset.sheet);
  h.addEventListener("pointerdown",function(e){y0=e.clientY;moved=false;h.setPointerCapture(e.pointerId)});
  h.addEventListener("pointermove",function(e){if(y0==null)return;var d=e.clientY-y0;if(Math.abs(d)>28){sheetStep(d<0?1:-1);y0=e.clientY;moved=true}});
  h.addEventListener("pointerup",function(){y0=null;});
  h.addEventListener("click",function(){if(moved){moved=false;return}var c=SH.indexOf($("sheet").dataset.sheet);sheet(c===2?0:c+1)});
  $("q").addEventListener("focus",function(){if(mob()&&$("sheet").dataset.sheet==="min")sheet("mid")});
}
/* ---------- boot ---------- */
function ui(){
  initSheet();
  var nc=[0,0,0,0,0];P.forEach(function(p){nc[p[5]]++});
  $("legend").innerHTML="<b>Map key</b><div>"+shapeSvg(0,18)+"National Park Service unit<em>"+P.length+"</em></div>"+'<div><span class="lg-v"></span>Visitor center</div><div><span class="lg-v shut"></span>Closed visitor center</div><div><span class="lg-p"></span>Unit boundary</div>';
  $("chips").innerHTML=SHORT.map(function(s,i){return'<button class="chip" data-g="'+i+'" aria-pressed="false">'+s+"</button>"}).join("");
  $("chips").onclick=function(e){var b=e.target.closest(".chip");if(!b)return;var g=+b.dataset.g;state.groups[g]=!state.groups[g];b.setAttribute("aria-pressed",!!state.groups[g]);applyFilters(false)};
  if(snapStale()){var oc=$("openChip");oc.disabled=true;oc.textContent="Closure data old";oc.title="The hours and closures from NPS are missing or more than a week old, so closed units cannot be hidden."}
  $("openChip").onclick=function(){state.hideClosed=!state.hideClosed;this.setAttribute("aria-pressed",state.hideClosed);applyFilters(false)};
  $("trailChip").onclick=function(){state.trails=!state.trails;this.setAttribute("aria-pressed",state.trails);applyFilters(false)};
  var sts={};P.forEach(function(p){sts[p[6]]=1});
  $("st").insertAdjacentHTML("beforeend",Object.keys(sts).sort().map(function(s){return'<option value="'+esc(s)+'">'+esc(s)+"</option>"}).join(""));
  $("st").onchange=function(){state.st=this.value;if(state.sel)clearSel(true,false);applyFilters(true)};
  // Up, Down, Home and End move between rows, so the list does not take one Tab per park.
  $("list").onkeydown=function(e){
    var k=e.key;if(e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||!/^(ArrowUp|ArrowDown|Home|End)$/.test(k))return;
    var rows=[].slice.call($("list").querySelectorAll("li button[data-c]")),i=rows.indexOf(e.target.closest("button[data-c]"));
    if(i<0)return;e.preventDefault();
    rows[k==="Home"?0:k==="End"?rows.length-1:Math.max(0,Math.min(rows.length-1,i+(k==="ArrowDown"?1:-1)))].focus();
  };
  $("list").onclick=function(e){if(e.target.closest("button[data-clear]")){clearFilters();return}var b=e.target.closest("button[data-c]");if(b&&ready)select(b.dataset.c,true)};
  $("clearFilters").onclick=clearFilters;
  $("sort").onchange=function(){setSort(this.value)};
  $("trRoutes").onchange=function(){state.routes=this.checked;syncTrails();writeUrl()};
  $("nearMe").onclick=function(){if(state.loc)locOff();else if(!state.locBusy)locate()};
  $("locMsg").onclick=function(e){var b=e.target.closest("button[data-loc]");if(!b)return;if(b.dataset.loc==="retry")locate();else if(b.dataset.loc==="state"){setMsg("");focusState(true)}};
  $("vcAll").addEventListener("change",function(){setTimeout(syncClear,0)});
  $("q").addEventListener("input",showAc);
  $("q").addEventListener("keydown",function(e){
    if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();if(!acItems.length)return;acIdx=(acIdx+(e.key==="ArrowDown"?1:-1)+acItems.length)%acItems.length;
      $("ac").querySelectorAll("li").forEach(function(li,i){li.setAttribute("aria-selected",i===acIdx)});$("q").setAttribute("aria-activedescendant","ao"+acIdx)}
    else if(e.key==="Enter"){e.preventDefault();pickAc(Math.max(acIdx,0))}
    else if(e.key==="Escape"){if(!$("ac").hidden){$("ac").hidden=true;$("q").setAttribute("aria-expanded","false");$("q").removeAttribute("aria-activedescendant");e.stopPropagation()}}});
  $("ac").addEventListener("mousedown",function(e){var li=e.target.closest("li[data-i]");if(li){e.preventDefault();pickAc(+li.dataset.i)}});
  $("q").addEventListener("blur",function(){setTimeout(function(){$("ac").hidden=true;$("q").setAttribute("aria-expanded","false");$("q").removeAttribute("aria-activedescendant")},120)});
  $("vcTog").onclick=function(){var cb=$("vcAll");cb.checked=!cb.checked;cb.dispatchEvent(new Event("change"))};
  $("vcAll").onchange=function(){
    if(!ready){this.checked=false;return}
    state.vcAll=this.checked;$("vcTog").setAttribute("aria-pressed",String(this.checked));
    if(this.checked){
      if(!map.getLayer("vcall"))map.addLayer({id:"vcall",type:"circle",source:"vcs",paint:Object.assign({"circle-radius":["interpolate",["linear"],["zoom"],4,4.5,7,6,10,9]},vcPaint())});
      if(!vcHandlers){vcHandlers=true;
        map.on("mousemove","vcall",function(e){map.getCanvas().style.cursor="pointer";var f=e.features[0];popup.setLngLat(f.geometry.coordinates).setHTML(esc(f.properties.n)+(f.properties.s?' <span class="vctag">'+esc(f.properties.s)+"</span>":"")).addTo(map)});
        map.on("mouseleave","vcall",function(){map.getCanvas().style.cursor="";popup.remove()});
        map.on("click","vcall",function(e){select(e.features[0].properties.c,true)});
      }
      map.setLayoutProperty("vcall","visibility","visible");
      // Show the whole US only from a zoomed-out view; keep a close-up where it is.
      if(map.getZoom()<5)map.fitBounds([[-126,23.5],[-65.5,50]],{padding:pad(20),duration:reduce?0:700});
    }else if(map.getLayer("vcall"))map.setLayoutProperty("vcall","visibility","none");
    writeUrl();
  };
  window.addEventListener("popstate",syncFromUrl);window.addEventListener("hashchange",syncFromUrl);
  /* "/" jumps to search, unless the visitor is typing somewhere or using a browser shortcut */
  document.addEventListener("keydown",function(e){
    if(e.key!=="/"||e.ctrlKey||e.metaKey||e.altKey||e.isComposing)return;
    var t=e.target;if(t.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))return;
    e.preventDefault();$("q").focus();$("q").select();
  });
  /* "?" lists the keyboard shortcuts (a native dialog: it traps focus, closes on Esc and returns focus) */
  var keys=$("keys");
  if(matchMedia("(hover:hover) and (pointer:fine)").matches)$("q").placeholder="Search name, state or code (/)";
  if(keys&&keys.showModal){
    $("keysBtn").onclick=function(){keys.showModal()};
    $("keysX").onclick=function(){keys.close()};
    keys.onclick=function(e){if(e.target===keys)keys.close()};
    keys.onkeydown=function(e){if(e.key==="Escape")e.stopPropagation()};
    document.addEventListener("keydown",function(e){
      if(e.key!=="?"||e.ctrlKey||e.metaKey||e.altKey||e.isComposing||keys.open)return;
      var t=e.target;if(t.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))return;
      e.preventDefault();keys.showModal();
    });
  }else $("keysBtn").hidden=true;
  document.addEventListener("keydown",function(e){if(e.key==="Escape"&&!e.defaultPrevented&&!e.isComposing&&state.sel&&ready)closeSel()});
  matchMedia("(prefers-color-scheme:dark)").addEventListener("change",function(){setTimeout(applyTheme,0)});
  readUrl();
  new MutationObserver(function(){setTimeout(applyTheme,0)}).observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]});
}
/* Data: entries embedded in INLINE (geo, ne, trails, visit) are used as they are. parks.json is a separate file, data/parks.json, fetched
   when the page starts; see docs/data-architecture.md. Every failure becomes a message the visitor can act on. */
function fetchLocal(u){
  if(Object.prototype.hasOwnProperty.call(INLINE,u))return Promise.resolve({ok:true,json:function(){return INLINE[u]}});
  return fetch("data/"+u,{cache:"no-cache"}).catch(function(){
    throw dataError(location.protocol==="file:"?"The park data cannot load when the page is opened as a file. Serve the folder (for example with python3 -m http.server) and open http://localhost:8000.":"The park data could not be downloaded. Check your connection, then try again.");
  });
}
var json=function(r){
  if(!r.ok)throw dataError("The park data could not be loaded (error "+r.status+"). Try again later.");
  return Promise.resolve().then(function(){return r.json()}).catch(function(){throw dataError("The park data file could not be read. Try again later.")});
};
$("loadRetry").onclick=function(){location.reload()};$("tileRetry").onclick=retryTiles;
fetchLocal("parks.json").then(json).then(function(d){
  if(!d||!Array.isArray(d.parks)||!d.parks.length||!d.vc||typeof d.vc!=="object"||!d.sb||typeof d.sb!=="object")throw dataError("The park data is incomplete. Try again later.");
  P=d.parks;VC=d.vc;INFO=d.info||{};SB=d.sb;computeTiers();
  P.forEach(function(p){byCode[p[0]]=p});
  var seen={};P.forEach(function(p){var k=shortName(p[1]);seen[k]=(seen[k]||0)+1});
  P.forEach(function(p){var k=shortName(p[1]);LBL[p[0]]=TRLBL[p[0]]||(seen[k]>1?p[1]:k)});
  SB["U.S. Virgin Islands"]=SB["United States Virgin Islands"]||[[-65.1,17.65],[-64.5,18.5]];
  SB["Northern Mariana Islands"]=SB["Northern Mariana Islands"]||SB["Commonwealth of the Northern Mariana Islands"]||[[145.12,14.125],[146.032,18.779]];
  ui();refreshList();
  return Promise.all([fetchLocal("geo.json").then(json),fetchLocal("ne.json").then(json)]);
}).then(function(r){
  GEO=r[0];NE=r[1];
  NE.parks.forEach(function(f){var b=PB[f.properties.c]||new maplibregl.LngLatBounds();(function w(c){if(typeof c[0]=="number")b.extend(c);else c.forEach(w)})(f.geometry.coordinates);PB[f.properties.c]=b;
    var g=f.geometry;(g.type==="Polygon"?[g.coordinates]:g.coordinates).forEach(function(q){q.forEach(function(r,n){PA[f.properties.c]=(PA[f.properties.c]||0)+(n?-1:1)*ringAcres(r)})})});
  TG=INLINE["trails.json"]||null;try{initTrails()}catch(e){TG=null;TF=[];TB={};TLEN={}}
  initMap();
}).catch(function(e){
  loadFail(loadReason(e));
  if(!P.length)$("list").innerHTML='<li class="empty">The park list could not be loaded. Reload the page to try again.</li>';
});
})();

(function(){var o=[];window.addEventListener("beforeprint",function(){o=[].slice.call(document.querySelectorAll("#card details:not([open])"));o.forEach(function(d){d.open=true})});window.addEventListener("afterprint",function(){o.forEach(function(d){d.open=false});o=[]})})();
(function(){var b=document.getElementById("thm"),t=document.getElementById("thmt"),r=document.documentElement,M=["auto","light","dark"],N=["Auto","Light","Dark"],i=0;
try{var v=localStorage.getItem("fap-theme");if(v&&M.indexOf(v)>-1)i=M.indexOf(v)}catch(e){}
function ap(){if(M[i]==="auto")r.removeAttribute("data-theme");else r.setAttribute("data-theme",M[i]);t.textContent=N[i];
  /* the browser bar follows the theme button; Auto goes back to each tag's own color scheme */
  document.querySelectorAll('meta[name="theme-color"]').forEach(function(m){
    var dark=M[i]==="dark"||(M[i]==="auto"&&/dark/.test(m.media));m.content=dark?"#241a12":"#3a2a1d";
  });b.setAttribute("aria-label","Theme: "+N[i]+". Press to change.");b.title="Theme: "+N[i]+". Press to change."}
ap();b.addEventListener("click",function(){i=(i+1)%3;ap();try{localStorage.setItem("fap-theme",M[i])}catch(e){}})})();
