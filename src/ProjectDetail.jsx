import React, {useEffect, useRef, useState} from 'react';
import {ReactFlow, Handle, Position, Controls, ViewportPortal, useUpdateNodeInternals} from '@xyflow/react';
import {timeAxis} from './timeAxis.js';
import {entryDensity} from './timelineRisk.js';
import {unitLabel} from './units.js';
import {WarningCircle} from '@phosphor-icons/react';
import {personLanes} from './personLanes.js';
import ClaimBar from './ClaimBar.jsx';
import './project-detail.css';

const num=value=>value==null?'—':Number(value).toLocaleString('zh-CN',{maximumFractionDigits:2});
const day=value=>Date.parse(value+'T00:00:00Z')/86400000;
const excluded=e=>['withdrawn','returned'].includes(e.status)||e.duplicate==='duplicate';

function PersonNode({data:d}){
  return <button className="project-lane-person nodrag" onClick={()=>d.onPerson(d.entry.person_id,d.entry.id)}>
    <strong>{d.person?.name}</strong><small>{d.person?.code} · {d.count} 条申报</small>
  </button>;
}
function ClaimNode({data:d}){ return <ClaimBar data={d} className="project-flow-claim"/>; }

function SumNode({id,data:d}){
  const updateNodeInternals=useUpdateNodeInternals();
  const handles=d.entries.map(e=>`${e.id}:${excluded(e)}`).join('|')+d.rowHeight+':'+d.groupGap;
  useEffect(()=>{updateNodeInternals(id);},[id,handles,updateNodeInternals]);
  const values=d.values;
  return <aside className="project-flow-sum nodrag nopan" aria-label="项目累计来源">
    <h3>完整申报累计 <small>工日</small></h3>
    {d.lanes.map((lane,laneIndex)=>{
      const active=lane.entries.filter(e=>!excluded(e)),missing=active.some(e=>values.get(e.id)==null);
      const subtotal=active.reduce((sum,e)=>sum+(values.get(e.id)??0),0);
      return <div className="project-person-sum" key={lane.personId} style={{height:lane.rows*d.rowHeight,marginBottom:laneIndex<d.lanes.length-1?d.groupGap:0}}>
        <div className="project-person-sum-heading"><span>{d.people.find(p=>p.id===lane.personId)?.name}{missing?' · 已知小计':' · 小计'}</span><b>{num(subtotal)}</b></div>
        {lane.entries.map(entry=><div className={`project-sum-term ${d.selected===entry.id?'is-selected':''}`} key={entry.id} style={{height:d.rowHeight}}>
          {!excluded(entry)&&<Handle type="target" id={entry.id} position={Position.Left} isConnectable={false} style={{top:42}}/>}
          <button onClick={()=>d.onSelect(entry.id)}><span className="claim-number">{d.numbers.get(entry.id)}</span><span>{excluded(entry)?'不计入':entry.unit==='工时'?`${num(entry.amount)} 工时 ÷ ${num(d.hours)}`:`${num(entry.amount)} ${unitLabel(entry.unit)}`}</span><b>{excluded(entry)?'—':num(values.get(entry.id))}</b></button>
        </div>)}
      </div>;
    })}
    <div className="project-sum-total"><span>{d.summary.missing_ids.length?'已知合计':'申报合计'}</span><strong>{num(d.summary.known_workdays)}<small> 工日</small></strong></div>
  </aside>;
}
const nodeTypes={person:PersonNode,claim:ClaimNode,sum:SumNode};

function ProjectTimeline({entries,people,summary,config,selected,onSelect,onPerson}){
  const host=useRef(null),instance=useRef(null);
  const [width,setWidth]=useState(1000),[viewport,setViewport]=useState({x:0,y:0,zoom:1});
  const zoom=viewport.zoom;
  const [compressGaps,setCompressGaps]=useState(true);
  useEffect(()=>{const observer=new ResizeObserver(([e])=>setWidth(e.contentRect.width));observer.observe(host.current);return()=>observer.disconnect();},[]);
  const fullWidth=Math.max(width,900),baseZoom=Math.min(1,width/900);
  useEffect(()=>{instance.current?.setViewport({x:0,y:0,zoom:baseZoom});setViewport({x:0,y:0,zoom:baseZoom});},[baseZoom]);
  const dated=entries.filter(e=>e.start&&e.end);
  const lanes=personLanes(entries),numbers=new Map(entries.map((e,i)=>[e.id,i+1]));
  const axis=timeAxis(dated,compressGaps);
  const left=148,right=fullWidth-256,timeWidth=right-left-56,top=60,rowHeight=72,groupGap=16;
  const x=date=>left+axis.fraction(day(date))*timeWidth;
  const height=top+Math.max(1,entries.length)*rowHeight+Math.max(0,lanes.length-1)*groupGap+76;
  const values=new Map(entries.map(e=>[e.id,entryDensity(e,config)?.days??(e.unit==='工日'?e.amount:e.unit==='工时'&&e.amount!=null?e.amount/config.hours_per_day:null)]));
  const nodes=lanes.flatMap((lane,laneIndex)=>{
    const person=people.find(p=>p.id===lane.personId);
    const laneTop=top+lane.startRow*rowHeight+laneIndex*groupGap;
    return [{id:'person-'+lane.personId,type:'person',position:{x:20,y:laneTop},data:{person,entry:lane.entries[0],count:lane.entries.length,onPerson},style:{width:120,height:60},initialWidth:120,initialHeight:60,selectable:false,focusable:false},...lane.entries.map((entry,index)=>{
    const valid=entry.start&&entry.end,density=entryDensity(entry,config);
    const barX=valid?x(entry.start):left;
    const barWidth=valid?Math.max(12,(axis.fraction(day(entry.end)+1)-axis.fraction(day(entry.start)))*timeWidth):Math.min(230,timeWidth);
    const captionWidth=Math.min(320,timeWidth),captionLeft=Math.max(left,Math.min(barX,left+timeWidth-captionWidth))-barX;
    const densityText=`${entry.work_content||'工作内容待补'}\n${density?`${num(density.days)} 工日 ÷ ${density.calendarDays} 个日历天 = ${num(density.perDay)} 工日/日历天，仅表示整段平均投入。`:'日期、数量或单位依据待补，不能计算平均密度。'}`;
    const data={entry,person,number:numbers.get(entry.id),included:!excluded(entry),highlighted:selected===entry.id,density,densityText,onSelect,onPerson,compact:barWidth<240,captionLeft,captionWidth,captionMinLeft:left-barX,captionMaxRight:left+timeWidth-barX};
    return {id:'claim-'+entry.id,type:'claim',position:{x:barX,y:laneTop+index*rowHeight+21},data,
        style:{width:barWidth,height:42},initialWidth:barWidth,initialHeight:42,selectable:false,focusable:false};
    })];
  });
  nodes.push({id:'sum',type:'sum',position:{x:right,y:top-35},data:{entries,people,summary,values,lanes,numbers,rowHeight,groupGap,selected,onSelect,hours:config.hours_per_day},style:{width:242,height:height-top},initialWidth:242,initialHeight:height-top,selectable:false,focusable:false});
  const edges=entries.filter(e=>!excluded(e)).map(e=>({id:'sum-'+e.id,source:'claim-'+e.id,target:'sum',targetHandle:e.id,type:'smoothstep',style:{stroke:'var(--accent)',strokeWidth:selected===e.id?2.2:1.1,opacity:selected&&selected!==e.id?.2:.65},selectable:false,focusable:false}));
  const reset=()=>{instance.current?.setViewport({x:0,y:0,zoom:baseZoom});setViewport({x:0,y:0,zoom:baseZoom});};
  return <section className="project-chart" aria-label="项目人员投入泳道图">
    <div className="project-chart-heading"><h3>人员投入轨迹</h3><span>蓝色深浅与底纹表示平均工日 / 日历天</span><div className="project-chart-actions">{axis.gaps.length>0&&<button className="btn btn-ghost btn-sm" aria-pressed={compressGaps} onClick={()=>setCompressGaps(value=>!value)}>{compressGaps?'展开空档':'折叠空档'}</button>}<button className="btn btn-ghost btn-sm" onClick={reset}>适配视图</button></div></div>
    <div className="project-flow" ref={host} style={{height:Math.ceil(height*baseZoom)}}>
      <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} onInit={flow=>{instance.current=flow;flow.setViewport({x:0,y:0,zoom:baseZoom});}} defaultViewport={{x:0,y:0,zoom:baseZoom}}
        minZoom={baseZoom} maxZoom={baseZoom*2} onMove={(_,nextViewport)=>setViewport(nextViewport)} nodesDraggable={false} nodesConnectable={false} elementsSelectable={false}
        panOnDrag={zoom>baseZoom+.01} panOnScroll={false} zoomOnScroll={false} zoomOnDoubleClick={false} zoomOnPinch={false} preventScrolling={false}
        translateExtent={[[0,0],[fullWidth,height]]} proOptions={{hideAttribution:true}}>
        <Controls showInteractive={false} onFitView={reset}/>
        <ViewportPortal>{axis.compressed&&axis.gaps.map(gap=><div className="project-axis-break" key={gap.start} style={{left:left+axis.fraction(gap.start)*timeWidth,width:(axis.fraction(gap.end)-axis.fraction(gap.start))*timeWidth,top:34,height:height-110}}><span title={`${gap.from} — ${gap.to}，无申报空档`}>//</span></div>)}{lanes.map((lane,index)=><div className="project-person-ground" key={lane.personId} style={{left:12,top:top+lane.startRow*rowHeight+index*groupGap-7,width:right-28,height:lane.rows*rowHeight}}/>)}</ViewportPortal>
      </ReactFlow>
      <div className="project-axis" style={{left:viewport.x+left*zoom,top:viewport.y+15*zoom,width:timeWidth*zoom}}>{dated.length?axis.ticks.map((tick,index)=><span key={index} style={{left:axis.fraction(tick.day)*100+'%'}}>{new Date(tick.day*86400000).toISOString().slice(0,10).replaceAll('-','/')}</span>):'尚无完整投入日期'}</div>
    </div>
  </section>;
}

export default function ProjectDetail({project,state,summary,onBack,onEditProject,onAdd,onExport,onEditEntry,onDeleteEntry,onPerson,search}){
  const [selected,setSelected]=useState('');
  const entryRefs=useRef(new Map());
  const entries=state.entries.filter(e=>e.project_id===project.id);
  function select(id){setSelected(id);entryRefs.current.get(id)?.scrollIntoView({block:'nearest',behavior:'smooth'});}
  const delta=summary.difference_workdays,knownDelta=summary.known_difference_workdays;
  const incomplete=summary.missing_ids.length>0||summary.uncertain_ids.length>0;
  return <div className="page-scroll project-detail">
    <div className="project-detail-heading"><button className="btn btn-ghost btn-sm" onClick={onBack}>← 返回项目</button><h2>{project.name}<small>{project.code}</small></h2><div className="header-space"/><button className="btn btn-ghost btn-sm" onClick={onEditProject}>编辑项目 / 预计工时</button><button className="btn btn-ghost btn-sm" onClick={onAdd}>录入 / 导入</button><button className="btn btn-ghost btn-sm" onClick={onExport}>导出核查</button></div>
    <div className="project-totals" aria-label="项目预计工时对比">
      <div><span>预计总工时</span><strong>{num(summary.expected_workdays)}<small> 工日</small></strong><small>{project.expected_amount!=null?`预设 ${num(project.expected_amount)} ${project.expected_unit||'工日'}`:'点击编辑项目设置'}</small></div>
      <div><span>{summary.missing_ids.length?'已知申报工时':'已申报总工时'}</span><strong>{num(summary.known_workdays)}<small> 工日</small></strong><small>{summary.included_ids.length} 条计入 · {summary.excluded_ids.length} 条不计入</small></div>
      <div><span>{incomplete?'已知差额':delta>0?'超出工时':'剩余工时'}</span><strong>{num(delta==null&&incomplete?knownDelta:delta==null?null:Math.abs(delta))}<small> 工日</small></strong><small>{summary.status}</small></div>
      <div><span>预计工时使用比例</span><div className="project-usage-value"><strong>{summary.usage_ratio==null?'—':num(summary.usage_ratio*100)+'%'}</strong>{knownDelta>1e-9&&<span className="project-overrun-flag rank-2" role="status" title={`已知申报超出预计 ${num(knownDelta)} 工日`}><WarningCircle size={15} weight="fill" aria-hidden="true"/>{incomplete?'已知超出':'超出预计'}</span>}</div><small>{summary.expected_workdays===0?'预计为 0，不计算比例':incomplete?'资料待补 / 待核，比例仅按已知数量理解':'按完整申报量汇总'}</small></div>
    </div>
    <div className="project-summary-note"><span className={`badge badge-soft ${knownDelta>1e-9?'rank-2':incomplete?'rank-pending':''}`}>{summary.status}</span><span>实施期 {project.impl_start||'待补'} — {project.impl_end||'待补'} · 1 工日 = {num(state.config.hours_per_day)} 工时</span>{summary.missing_ids.length>0&&<span>{summary.missing_ids.length} 条数量或换算待补，总量尚不完整</span>}{summary.uncertain_ids.length>0&&<span>{summary.uncertain_ids.length} 条待核重复，暂按申报计入</span>}<details><summary>汇总口径</summary><p>按本项目完整申报量累计，不按日期交叉分摊。已确认重复、已撤回、已退回记录不计入。预计工时比较独立于人员工期风险，不自动形成审减结论。</p></details></div>
    {entries.length?<ProjectTimeline entries={entries} people={state.people} summary={summary} config={state.config} selected={selected} onSelect={select} onPerson={onPerson}/>:<div className="empty">暂无申报，可从“录入 / 导入”添加人员工时。</div>}
    <section className="project-person-details" aria-label="项目人员申报明细">
      <h3>人员与工作内容 <small>{summary.people.length} 人</small></h3>
      {summary.people.filter(item=>{const person=state.people.find(p=>p.id===item.person_id);return !search||`${person.name} ${person.code} ${person.company} ${entries.filter(e=>e.person_id===person.id).map(e=>e.work_content||'').join(' ')}`.includes(search);}).map(item=>{const person=state.people.find(p=>p.id===item.person_id);return <article key={person.id}>
        <div className="project-person-heading"><button className="text-link" onClick={()=>onPerson(person.id)}>{person.name}（{person.code}）</button><span>{person.company}</span><b>{item.missing_ids.length?'已知小计':'小计'} {num(item.known_workdays)} 工日</b></div>
        <table className="table table-sm"><thead><tr><th>申报</th><th>工作内容</th><th>投入期间</th><th>原始申报</th><th>参与状态</th><th>操作</th></tr></thead><tbody>{entries.filter(e=>e.person_id===person.id).map(entry=><tr key={entry.id} ref={el=>{if(el)entryRefs.current.set(entry.id,el);else entryRefs.current.delete(entry.id);}} className={selected===entry.id?'selected-row':''}>
          <td>{entries.findIndex(e=>e.id===entry.id)+1}</td><td>{entry.work_content||'待补充'}</td><td>{entry.start||'待补'} — {entry.end||'待补'}</td><td>{num(entry.amount)} {unitLabel(entry.unit)}</td><td>{excluded(entry)?'不计入':summary.uncertain_ids.includes(entry.id)?'待核重复 · 暂计入':'计入'}</td><td><button className="btn btn-ghost btn-sm" onClick={()=>onEditEntry(entry)}>编辑</button><button className="btn btn-ghost btn-sm delete-record" onClick={()=>onDeleteEntry(entry)}>删除</button></td>
        </tr>)}</tbody></table>
      </article>;})}
    </section>
  </div>;
}
