// Non-authoritative PUBLIC_ONLY commercial reconciliation pilot; no technical merges.
import {readFileSync,writeFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {resolve} from "node:path";
import {fileURLToPath} from "node:url";
export function buildTeslaPilot(inv, sourceBlob) {
 if(inv.nexus_scope!=="PUBLIC_ONLY") throw Error("PUBLIC_ONLY required");
 const rows=inv.configurations.filter(r=>r.make==="Tesla"&&["Model 3","Model Y"].includes(r.model));
 const labels={base_rwd:"RWD",lr_rwd:"Premium Long Range RWD",lr_awd:"Premium Long Range AWD",performance:"Performance AWD",sr_plus:"Standard Range Plus"};
 const aliases={"standard range rwd":"base_rwd","rwd":"base_rwd","hinterradantrieb":"base_rwd","long range rwd":"lr_rwd","long range rwd (maximum range)":"lr_rwd","long range awd":"lr_awd","performance":"performance","performance awd":"performance","standard range plus":"sr_plus"};
 const groups=new Map(),unresolved=[],byId=new Map(rows.map(r=>[r.config_id,r]));
 for(const r of rows){
   const entry={config_id:r.config_id,model:r.model,raw_variant:r.variant,recorded_model_year:r.model_year??null,recorded_body_style:r.body_style??null,recorded_drivetrain:r.drivetrain??null,identity_status:r.identity_status,market_observation_count:(r.market_observations??[]).length,conflict_count:(r.conflicts??[]).length,quarantine_notice_count:(r.quarantine_notices??[]).length};
   const key=aliases[String(r.variant??"").toLowerCase().trim()];
   const historical=r.model==="Model 3"?r.generation==="Pre-Highland":r.generation==="Pre-Juniper";
   const current=r.model==="Model 3"?r.generation==="Highland":r.generation==="Juniper";
   if(!key||(!historical&&!current)||r.identity_status!=="RESOLVED_CONFIGURATION"||(current&&key==="sr_plus")){unresolved.push(entry);continue;}
   const id=["tesla",r.model.toLowerCase().replace(" ","-"),r.generation.toLowerCase(),key].join(".");
   const historyLabel={base_rwd:"Standard Range RWD",lr_rwd:"Long Range RWD",lr_awd:"Long Range AWD",performance:"Performance AWD",sr_plus:"Standard Range Plus"};
   if(!groups.has(id))groups.set(id,{commercial_group_id:id,model:r.model,generation:r.generation,commercial_label:historical?historyLabel[key]:labels[key],classification:historical?"HISTORICAL_COMMERCIAL_FAMILY":"CURRENT_NAME_CANDIDATE_GROUP",production_from:null,production_to:null,technical_resolution:"UNVERIFIED",members:[]});
   groups.get(id).members.push(entry);
 }
 const result=[...groups.values()].sort((a,b)=>a.commercial_group_id.localeCompare(b.commercial_group_id));
 for(const g of result){g.members.sort((a,b)=>a.config_id.localeCompare(b.config_id));g.pair_review=[];for(let i=0;i<g.members.length;i++)for(let j=i+1;j<g.members.length;j++){const a=byId.get(g.members[i].config_id),b=byId.get(g.members[j].config_id);const differing=Object.keys(a.specs??{}).filter(k=>a.specs[k]!=null&&b.specs?.[k]!=null&&a.specs[k]!==b.specs[k]).sort();g.pair_review.push({left:a.config_id,right:b.config_id,differing_nonnull_spec_fields:differing,disposition:differing.length?"KEEP_DISTINCT_PENDING_EVIDENCE":"NO_MERGE_WITHOUT_EXACT_IDENTITY"});}}
 unresolved.sort((a,b)=>a.config_id.localeCompare(b.config_id));
 const all=[...result.flatMap(g=>g.members),...unresolved].map(r=>r.config_id);
 if(all.length!==rows.length||new Set(all).size!==rows.length||all.some(id=>!byId.has(id)))throw Error("lossy membership");
 return {schema_version:1,scope:"PUBLIC_ONLY",purpose:"NON_AUTHORITATIVE_COMMERCIAL_RECONCILIATION_PILOT",source_inventory_git_blob:sourceBlob,source_records:rows.length,by_model:Object.fromEntries(["Model 3","Model Y"].map(m=>[m,rows.filter(r=>r.model===m).length])),commercial_groups:result,unresolved_observations:unresolved,summary:{groups:result.length,current_name_candidate_groups:result.filter(g=>g.classification==="CURRENT_NAME_CANDIDATE_GROUP").length,historical_groups:result.filter(g=>g.classification==="HISTORICAL_COMMERCIAL_FAMILY").length,unresolved:unresolved.length,technical_merges:0,financial_promotions:0},limitations:["Candidate grouping only; not an offer authorization or technical identity resolution.","No production interval inferred from model years or offer dates.","No technical specifications, prices, identifiers or engine readiness transferred between records.","Requires market-specific OEM offer evidence and exact technical linkage before runtime adoption."]};
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const raw=readFileSync(new URL("../data/inventory/consolidated_vehicle_inventory.json",import.meta.url));
 const blob=createHash("sha1").update("blob "+raw.length+"\0").update(raw).digest("hex");
 const pilot=buildTeslaPilot(JSON.parse(raw),blob);
 writeFileSync(new URL("../data/inventory/tesla_commercial_reconciliation_pilot.json",import.meta.url),JSON.stringify(pilot,null,2)+"\n");
}
