/* Ocho Zorg: interactieve weekagenda voor behandelaren. Geen externe dependencies. */
let calMonday=startOfWeek(new Date()),calSlots=[],calDrag=null,calSuppressClick=false;
function startOfWeek(d){let a=new Date(d.getFullYear(),d.getMonth(),d.getDate());a.setDate(a.getDate()-(a.getDay()+6)%7);return a}
function dateKey(d){return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')}
function isoLocal(d){return dateKey(d)+'T'+String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0')}
function niceDay(d){return d.toLocaleDateString('nl-NL',{weekday:'short',day:'numeric',month:'short'})}
function slotTitle(s){return s.title||`${s.duration_minutes} minuten - Beschikbaar gesteld`}
function openSlotEditor(s){let dialog=el('slot-dialog'),booked=Boolean(s&&s.booked);el('slot-id').value=s?.id||'';el('slot-dialog-heading').textContent=s?'Tijdslot aanpassen':'Beschikbaarheid toevoegen';el('slot-start').value=s?.start_at||'';el('slot-duration').value=String(s?.duration_minutes||Number(el('cal-duration').value));el('slot-title').value=s?slotTitle(s):`${el('slot-duration').value} minuten - Beschikbaar gesteld`;el('slot-start').disabled=booked;el('slot-duration').disabled=booked;el('slot-edit-hint').textContent=booked?'Dit tijdslot is al geboekt. Alleen de titel kan worden gewijzigd.':'Wijzig datum, begintijd, duur en titel naar wens.';dialog.showModal();if(s)el('slot-title').focus()}
function availabilityCalendar(){
 const host=el('calendar-week');if(!host)return;
 let mon=new Date(calMonday),sun=new Date(mon);sun.setDate(sun.getDate()+6);
 el('cal-range').textContent=mon.toLocaleDateString('nl-NL',{day:'numeric',month:'long',year:'numeric'})+' – '+sun.toLocaleDateString('nl-NL',{day:'numeric',month:'long',year:'numeric'});
 const days=Array.from({length:7},(_,i)=>{let d=new Date(mon);d.setDate(d.getDate()+i);return d});
 const today=dateKey(new Date());let head='<div class="cal-hour-head">Tijd</div>'+days.map(d=>`<div class="cal-day-head ${dateKey(d)===today?'today':''}">${esc(niceDay(d))}</div>`).join('');
 const slots=calSlots;
 let cells='';
 for(let step=0;step<48;step++){
  let hour=8+Math.floor(step/4),minute=(step%4)*15;
  cells+=`<div class="cal-hour">${step%4===0?String(hour).padStart(2,'0')+':00':''}</div>`;
  for(let i=0;i<7;i++){
   const d=new Date(days[i]);d.setHours(hour,minute,0,0);const at=isoLocal(d),end=d.getTime()+15*60*1000;
   const existing=slots.find(x=>{let st=new Date(x.start_at).getTime();return st<=d.getTime()&&st+x.duration_minutes*60*1000>end-1});
   const starts=existing&&existing.start_at===at;
   let cls=existing?'occupied '+(existing.booked?'booked':''):'';
   cells+=`<div class="cal-cell ${step%4===0?'hour':''} ${cls}" role="button" tabindex="0" data-at="${at}" ${existing?`data-existing="${existing.id}"`:''} aria-label="${esc(at)}${existing?' bestaand tijdslot':''}">${starts?`<span class="cal-event">${esc(slotTitle(existing))}</span>`:''}</div>`;
  }
 }
 host.innerHTML=head+cells;wireCalendarDrag(host);
 host.querySelectorAll('[data-at]').forEach(cell=>{const activate=()=>{if(calSuppressClick){calSuppressClick=false;return}if(cell.dataset.existing){let s=slots.find(x=>String(x.id)===cell.dataset.existing);if(s)openSlotEditor(s)}else openSlotEditor({start_at:cell.dataset.at,duration_minutes:Number(el('cal-duration').value),title:`${el('cal-duration').value} minuten - Beschikbaar gesteld`})};cell.onclick=activate;cell.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();activate()}}});
}
/* v0.8: slepen in de weekagenda (muis/pen). Aanraakschermen houden de klikbediening, zodat scrollen blijft werken. */
function addMinutes(at,m){return isoLocal(new Date(new Date(at).getTime()+m*60000))}
function hhmm(at){return at.slice(11,16)}
function calCell(at){return el('calendar-week').querySelector(`[data-at="${at}"]`)}
function clearDragMarks(){el('calendar-week').querySelectorAll('.selecting,.drop-target,.drag-source').forEach(x=>x.classList.remove('selecting','drop-target','drag-source'))}
function selectionRange(a,b){
 /* Begin en eind (exclusief) van een sleepselectie binnen één dag; de selectie stopt bij een bezet kwartier. */
 if(a.slice(0,10)!==b.slice(0,10))b=a;
 if(b>=a){let last=a;while(last<b){const n=addMinutes(last,15),c=calCell(n);if(!c||c.dataset.existing)break;last=n}return{start:a,end:addMinutes(last,15)}}
 let first=a;while(first>b){const n=addMinutes(first,-15),c=calCell(n);if(!c||c.dataset.existing)break;first=n}return{start:first,end:addMinutes(a,15)};
}
function paintSelection(r){clearDragMarks();for(let at=r.start;at<r.end;at=addMinutes(at,15)){const c=calCell(at);if(c)c.classList.add('selecting')}}
function paintMove(slot,start){clearDragMarks();for(let at=slot.start_at;at<addMinutes(slot.start_at,slot.duration_minutes);at=addMinutes(at,15)){const c=calCell(at);if(c)c.classList.add('drag-source')}for(let at=start;at<addMinutes(start,slot.duration_minutes);at=addMinutes(at,15)){const c=calCell(at);if(c)c.classList.add('drop-target')}}
function cellAt(x,y){const t=document.elementFromPoint(x,y);return t&&t.closest?t.closest('#calendar-week [data-at]'):null}
async function createRange(r){
 const total=Math.round((new Date(r.end)-new Date(r.start))/60000),dur=Number(el('cal-duration').value);
 if([30,45,60].includes(total)){openSlotEditor({start_at:r.start,duration_minutes:total,title:`${total} minuten - Beschikbaar gesteld`});return}
 if(total<30){openSlotEditor({start_at:r.start,duration_minutes:dur,title:`${dur} minuten - Beschikbaar gesteld`});return}
 const count=Math.floor(total/dur);
 if(!confirm(`${count} tijdslot${count===1?'':'en'} van ${dur} minuten aanmaken van ${hhmm(r.start)} tot ${hhmm(addMinutes(r.start,count*dur))}?`+(total%dur?`\nDe laatste ${total%dur} minuten passen niet in een heel tijdslot en worden overgeslagen.`:'')))return;
 let ok=0,failed=[];
 for(let i=0;i<count;i++){const at=addMinutes(r.start,i*dur);try{await api('availability',{start_at:at,duration_minutes:dur,title:`${dur} minuten - Beschikbaar gesteld`});ok++}catch(err){failed.push(hhmm(at)+': '+err.message)}}
 await refresh();toast(failed.length?`${ok} aangemaakt, ${failed.length} niet: ${failed[0]}`:`${ok} tijdsloten gepubliceerd`);
}
async function moveSlot(slot,start){
 if(start===slot.start_at)return;
 try{await api('availability-update',{slot_id:slot.id,start_at:start,duration_minutes:slot.duration_minutes,title:slotTitle(slot)});await refresh();toast(`Tijdslot verplaatst naar ${dateText(start)}`)}catch(err){await refresh();toast(err.message)}
}
function wireCalendarDrag(host){
 host.onpointerdown=e=>{
  if(e.pointerType==='touch'||e.button!==0)return;const cell=e.target.closest('[data-at]');if(!cell)return;
  if(cell.dataset.existing){const s=calSlots.find(x=>String(x.id)===cell.dataset.existing);if(!s||s.booked||past(s.start_at))return;calDrag={mode:'move',slot:s,offset:Math.round((new Date(cell.dataset.at)-new Date(s.start_at))/60000),x:e.clientX,y:e.clientY,moved:false,target:s.start_at}}
  else calDrag={mode:'new',anchor:cell.dataset.at,range:{start:cell.dataset.at,end:addMinutes(cell.dataset.at,15)},x:e.clientX,y:e.clientY,moved:false};
  e.preventDefault();
 };
}
window.addEventListener('pointermove',e=>{
 if(!calDrag)return;if(!calDrag.moved&&Math.hypot(e.clientX-calDrag.x,e.clientY-calDrag.y)<6)return;
 calDrag.moved=true;el('calendar-week').classList.add('dragging');const c=cellAt(e.clientX,e.clientY);if(!c)return;
 if(calDrag.mode==='new'){calDrag.range=selectionRange(calDrag.anchor,c.dataset.at);paintSelection(calDrag.range)}
 else{const start=addMinutes(c.dataset.at,-calDrag.offset);calDrag.target=start;paintMove(calDrag.slot,start)}
});
window.addEventListener('pointerup',()=>{
 if(!calDrag)return;const d=calDrag;calDrag=null;const host=el('calendar-week');if(host)host.classList.remove('dragging');
 if(!d.moved)return;calSuppressClick=true;setTimeout(()=>{calSuppressClick=false},0);clearDragMarks();
 if(d.mode==='new')createRange(d.range);else moveSlot(d.slot,d.target);
});
window.addEventListener('keydown',e=>{if(e.key==='Escape'&&calDrag){calDrag=null;clearDragMarks();const h=el('calendar-week');if(h)h.classList.remove('dragging')}});
function renderAvailability(slots){
 if(!el('calendar-week'))return;
 calSlots=slots||[];availabilityCalendar();
 const target=el('therapist-slots');const sorted=[...calSlots].sort((a,b)=>a.start_at.localeCompare(b.start_at));
 target.innerHTML=sorted.length?sorted.map(s=>`<div class="slot-row" data-slot="${s.id}"><span class="muted">${esc(dateText(s.start_at))} · ${s.duration_minutes} min</span><h4 tabindex="0" title="Dubbelklik om te bewerken" data-edit-title="${s.id}">${esc(slotTitle(s))}</h4><span class="pill">${s.booked?'Geboekt':past(s.start_at)?'Verlopen':'Beschikbaar'}</span><div><button class="secondary" data-edit-slot="${s.id}">Bewerken</button>${!s.booked&&!past(s.start_at)?` <button class="secondary" data-remove-slot="${s.id}">Verwijderen</button>`:''}</div></div>`).join(''):'<p class="muted">Nog geen tijdsloten gepubliceerd. Klik op een datum en tijd in de agenda.</p>';
 target.querySelectorAll('[data-edit-title]').forEach(x=>{x.ondblclick=()=>openSlotEditor(calSlots.find(s=>s.id===Number(x.dataset.editTitle)));x.onkeydown=e=>{if(e.key==='Enter')openSlotEditor(calSlots.find(s=>s.id===Number(x.dataset.editTitle)))}});
 target.querySelectorAll('[data-edit-slot]').forEach(b=>b.onclick=()=>openSlotEditor(calSlots.find(s=>s.id===Number(b.dataset.editSlot))));
 target.querySelectorAll('[data-remove-slot]').forEach(b=>b.onclick=async()=>{if(!confirm('Dit tijdslot verwijderen?'))return;try{await api('availability-remove',{slot_id:Number(b.dataset.removeSlot)});await refresh();toast('Tijdslot verwijderd')}catch(err){toast(err.message)}});
}
el('cal-prev').onclick=()=>{calMonday.setDate(calMonday.getDate()-7);availabilityCalendar()};
el('cal-next').onclick=()=>{calMonday.setDate(calMonday.getDate()+7);availabilityCalendar()};
el('cal-today').onclick=()=>{calMonday=startOfWeek(new Date());availabilityCalendar()};
el('slot-cancel').onclick=()=>el('slot-dialog').close();
el('slot-duration').onchange=()=>{if(!el('slot-id').value||/^\d+ minuten - Beschikbaar gesteld$/.test(el('slot-title').value))el('slot-title').value=`${el('slot-duration').value} minuten - Beschikbaar gesteld`};
el('slot-editor').onsubmit=async e=>{e.preventDefault();let sid=el('slot-id').value;let payload={start_at:el('slot-start').value,duration_minutes:Number(el('slot-duration').value),title:el('slot-title').value.trim()};if(!payload.title){toast('Vul een titel in');return}try{if(sid)await api('availability-update',{slot_id:Number(sid),...payload});else await api('availability',payload);el('slot-dialog').close();await refresh();toast(sid?'Tijdslot bijgewerkt':'Beschikbaarheid gepubliceerd')}catch(err){toast(err.message)}};
