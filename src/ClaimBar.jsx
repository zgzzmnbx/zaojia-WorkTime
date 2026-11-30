import React, {useLayoutEffect,useRef,useState} from 'react';
import {Handle, Position} from '@xyflow/react';
import {unitLabel} from './units.js';
import './flow-timeline.css';

const num=value=>value==null?'—':Number(value).toLocaleString('zh-CN',{maximumFractionDigits:2});
const date=value=>value?.replaceAll('-','/')||'日期待补';

export default function ClaimBar({data:d,className=''}){
  const caption=useRef(null),bar=useRef(null);
  const [labelWidth,setLabelWidth]=useState(300),[barWidth,setBarWidth]=useState(0);
  useLayoutEffect(()=>{
    if(!d.compact)return;
    const observer=new ResizeObserver(()=>{
      if(caption.current)setLabelWidth(caption.current.offsetWidth);
      if(bar.current)setBarWidth(bar.current.offsetWidth);
    });
    if(caption.current)observer.observe(caption.current);
    if(bar.current)observer.observe(bar.current);
    return()=>observer.disconnect();
  },[d.compact]);
  const entry=d.entry,name=d.name||d.person?.name||'';
  const endLabel=entry.start&&entry.end&&entry.start.slice(0,4)===entry.end.slice(0,4)?date(entry.end).slice(5):date(entry.end);
  const label=<><span className="claim-number">{d.number}</span><span className="flow-claim-dates">{date(entry.start)} — {endLabel}</span><strong>{num(entry.amount)}<small>{unitLabel(entry.unit)}</small></strong></>;
  const highlight=value=>d.onHighlight?.(value);
  const captionLeft=Math.max(d.captionMinLeft??d.captionLeft??0,Math.min(0,(d.captionMaxRight??d.captionWidth??320)-labelWidth));
  const pointerLeft=Math.max(12,Math.min(labelWidth-12,barWidth/2-captionLeft));
  const title=`${name} · ${entry.start||'日期待补'}—${entry.end||'日期待补'} · ${num(entry.amount)}${unitLabel(entry.unit)}\n${d.densityText||'整段平均投入密度，不代表逐日实际投入。'}`;
  return <div className={`flow-claim ${className} ${d.included?'included':'excluded'} ${d.highlighted?'linked':''}`} data-entry-id={entry.id}>
    {d.compact&&<button ref={caption} type="button" className="claim-overflow-caption nodrag" style={{left:captionLeft,maxWidth:d.captionWidth,'--caption-pointer':`${pointerLeft}px`}}
      title={title} onClick={()=>d.onSelect(entry.id)} onMouseEnter={()=>highlight(entry.id)} onMouseLeave={()=>highlight(null)} onFocus={()=>highlight(entry.id)} onBlur={()=>highlight(null)}>{label}<i className="claim-caption-pointer" aria-hidden="true"/></button>}
    <button ref={bar} tabIndex={d.compact?-1:undefined} className={`claim-button nodrag ${d.density?'has-density':''} ${!entry.start||!entry.end?'date-missing':''}`} data-density={d.density?.perDay}
      style={d.density?{'--density-tint':`${4+24*(d.density.perDay/(.5+d.density.perDay))}%`}:undefined}
      aria-label={d.ariaLabel||`查看${name}申报轨迹`} title={title}
      onClick={()=>d.onSelect(entry.id)} onMouseEnter={()=>highlight(entry.id)} onMouseLeave={()=>highlight(null)} onFocus={()=>highlight(entry.id)} onBlur={()=>highlight(null)}>
      {!d.compact&&label}
      {d.density?.perDay>0&&<span className="claim-density-strip" aria-hidden="true" style={{'--density-spacing':`${Math.max(8,Math.min(36,12/d.density.perDay))}px`}}/>}
    </button>
    <Handle type="source" position={Position.Right} isConnectable={false} className={d.included?'':'unused-handle'}/>
  </div>;
}
