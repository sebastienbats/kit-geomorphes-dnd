#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""EXPORT FOUNDRY NATIF — module Foundry VTT (v10–v12) : module.json + module.js + data.json + assets.
CLI : python foundry_native.py --seed 7 --ans 8 --out foundry_geomorphes"""
import os, json, shutil, argparse, random
import kit_extensions as K
import dynamique as D
import rencontres_dyn as R
import quetes as Q
MODULE_JSON={"id":"geomorphes-kit","title":"Kit Géomorphes D&D","description":"Import natif du kit : scènes seedées, tables, journaux, quêtes.",
 "version":"1.0.0","authors":[{"name":"Atelier Géomorphes"}],"esmodules":["module.js"],"compatibility":{"minimum":"10","verified":"12"}}
MODULE_JS=r"""/* Kit Géomorphes D&D — import natif (Foundry v10–v12) */
const MOD="geomorphes-kit";
Hooks.once("setup",()=>{const m=game.modules.get(MOD); if(m) m.api={importerKit};});
Hooks.once("ready",async()=>{
  if(!game.user.isGM) return;
  if(!(game.macros&&game.macros.getName("Import Kit Géomorphes")))
    await Macro.create({name:"Import Kit Géomorphes",type:"script",img:"icons/svg/map.svg",
      command:"game.modules.get('geomorphes-kit').api.importerKit();"});
  ui.notifications.info("Kit Géomorphes : macro 'Import Kit Géomorphes' ou bouton scènes.");
});
Hooks.on("getSceneControlButtons",(controls)=>{
  const sc=controls.find(c=>c.name==="scenes")||controls[0];
  if(sc) sc.tools.push({name:"geomorphesImport",title:"Importer le Kit Géomorphes",
    icon:"fas fa-map-location-dot",visible:game.user.isGM,button:true,onClick:()=>importerKit()});
});
async function loadData(){
  const r=await fetch("modules/"+MOD+"/data.json");
  if(!r.ok) throw new Error("data.json introuvable.");
  return r.json();
}
async function importerKit(){
  if(!game.user.isGM) return ui.notifications.warn("Réservé au MJ.");
  const data=await loadData(); let nS=0,nT=0,nJ=0;
  for(const s of data.scenes||[]){
    const sc=await Scene.create({name:s.name,img:"modules/"+MOD+"/"+s.img,width:s.width,height:s.height,
      padding:0,grid:{size:s.grid,type:1}});
    await sc.setFlag(MOD,"tuiles",s.tuiles||[]); await sc.setFlag(MOD,"peages",s.peages||[]);
    await sc.setFlag(MOD,"bords",s.bords||[]); nS++;
  }
  for(const t of data.tables||[]){
    await RollTable.create({name:t.name,formula:t.formula,
      results:(t.results||[]).map(r=>({type:0,text:r.text,range:r.range,weight:1}))}); nT++;
  }
  for(const j of data.journals||[]){
    const pages=(j.pages||[]).map((p,i)=>({name:p.name||("page "+i),type:"text",text:{content:String(p.content)}}));
    try{ await JournalEntry.create({name:j.name,pages}); }
    catch(e){ await JournalEntry.create({name:j.name,content:pages.map(p=>"<h3>"+p.name+"</h3>"+p.text.content).join("")}); }
    nJ++;
  }
  ChatMessage.create({content:"<b>Kit Géomorphes importé</b> : "+nS+" scène(s), "+nT+" table(s), "+nJ+" journal(aux)."});
}
"""
def export_foundry_module(out_dir,seed,png,grid,pol,monde,etats,fiches,tables_reg,quetes,bords,peages,ev,cell=72):
    base=os.path.abspath(out_dir); assets=os.path.join(base,"assets"); os.makedirs(assets,exist_ok=True)
    shutil.copy(png,os.path.join(assets,"carte.png"))
    w,h=len(grid[0]),len(grid)
    tuiles=[[{"id":t["id"],"rot":k,"fam":t["fam"]} for x,(t,k,e) in enumerate(row)] for y,row in enumerate(grid)]
    scenes=[{"name":"Aeloria — seed %d"%seed,"img":"assets/carte.png","width":w*cell+2*K.MARGE_SCHEMA,"height":h*cell+2*K.MARGE_SCHEMA,"grid":cell,
      "tuiles":tuiles,"peages":[list(p) for p in peages],"bords":[list(b) for b in bords]}]
    tables=[{"name":"Rencontres — %s"%K.G.TERRAINS.get(f,f),"formula":"1d20","results":[{"text":n,"range":[lo,hi]} for lo,hi,n,d,tu in tab]} for f,tab in tables_reg.items()]
    # CORRECTION LIGNE 62 : parenthésage du slice [-40:] sur la list comprehension
    chron_pages=([{"name":"An %d"%an,"content":txt} for an,txt,typ,k,xy in ev])[-40:]
    journals=[{"name":"Charte & légende","pages":[{"name":"Charte","content":"<ul>"+"".join("<li>%s</li>"%c for c in K.CHARTE)+"</ul>"}]},
     {"name":"Chronique politique","pages":chron_pages},
     {"name":"Armorial & devises","pages":[{"name":"%s %s"%(f["titre"],f["nom"]),"content":"%s — « %s » · cap. %s"%(f["blason"],f["devise"],f["capitale"])} for f in fiches]},
     {"name":"Quêtes","pages":[Q.page_vtt(q) for q in quetes]}]
    json.dump({"seed":seed,"scenes":scenes,"tables":tables,"journals":journals},open(os.path.join(base,"data.json"),"w",encoding="utf-8"),ensure_ascii=False)
    json.dump(MODULE_JSON,open(os.path.join(base,"module.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
    open(os.path.join(base,"module.js"),"w",encoding="utf-8").write(MODULE_JS)
    return base
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--seed",type=int,default=None); ap.add_argument("--ans",type=int,default=8)
    ap.add_argument("--w",type=int,default=11); ap.add_argument("--h",type=int,default=8)
    ap.add_argument("--royaumes",type=int,default=4); ap.add_argument("--nq",type=int,default=6)
    ap.add_argument("--cell",type=int,default=72); ap.add_argument("--out",default="foundry_geomorphes")
    a=ap.parse_args(); seed=a.seed if a.seed is not None else random.randrange(10**6)
    grid,pol,monde,etats,fiches,ev=R.pipeline(seed,a.w,a.h,a.royaumes,a.ans)
    rng=random.Random(seed+4242); quetes=Q.generer_quetes(monde,etats,ev,fiches,rng,a.nq)
    P=R.precompute(monde,etats); tables_reg,_=R.tables_regionales_dyn(grid,P)
    img=D.frame(monde,K.G.rendu_schema(grid,cell=a.cell),K.MARGE_SCHEMA,a.cell,a.ans,[],etats)
    bords,peages=K.bords_politique(grid,pol); K.overlay_politique(img,grid,pol,bords,peages,a.cell,K.MARGE_SCHEMA)
    png=os.path.join(a.out+"_carte.png"); img.save(png)
    base=export_foundry_module(a.out,seed,png,grid,pol,monde,etats,fiches,tables_reg,quetes,bords,peages,ev,a.cell)
    print("module Foundry → %s/ (module.json, module.js, data.json, assets/carte.png)"%base)
    print("Installation : copier dans Data/modules/geomorphes-kit/ puis activer ; bouton 🗺️ des contrôles de scène ou macro 'Import Kit Géomorphes'.")
