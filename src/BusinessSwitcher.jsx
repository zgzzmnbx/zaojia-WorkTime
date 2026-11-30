import React, {useEffect, useRef, useState} from 'react';
import {CaretDown, Check} from '@phosphor-icons/react';

const systems=[['settlement','结算系统'],['investment','投资审核系统']];

export default function BusinessSwitcher({value,urlFor}){
  const root=useRef(null),trigger=useRef(null);
  const [open,setOpen]=useState(false);
  useEffect(()=>{
    const outside=event=>{if(!root.current?.contains(event.target))setOpen(false);};
    document.addEventListener('pointerdown',outside);
    return()=>document.removeEventListener('pointerdown',outside);
  },[]);
  function focusItem(index){root.current?.querySelectorAll('[role="menuitemradio"]')[index]?.focus();}
  return <div ref={root} className="business-switcher" onBlur={event=>{if(!event.currentTarget.contains(event.relatedTarget))setOpen(false);}}
    onKeyDown={event=>{if(event.key==='Escape'){event.preventDefault();setOpen(false);trigger.current?.focus();}}}>
    <button ref={trigger} type="button" className="business-switch-trigger" aria-label="切换业务系统" aria-haspopup="menu" aria-expanded={open} aria-controls="business-system-menu"
      onClick={()=>setOpen(current=>!current)} onKeyDown={event=>{
        if(event.key==='ArrowDown'||event.key==='ArrowUp'){
          event.preventDefault();setOpen(true);
          requestAnimationFrame(()=>focusItem(event.key==='ArrowDown'?0:systems.length-1));
        }
      }}>
      <span>{systems.find(([id])=>id===value)[1]}</span><CaretDown size={11} aria-hidden="true"/>
    </button>
    {open&&<ul id="business-system-menu" role="menu" aria-label="业务系统" className="business-switch-menu"
      onKeyDown={event=>{
        const index=[...event.currentTarget.querySelectorAll('a')].indexOf(document.activeElement);
        if(['ArrowDown','ArrowUp','Home','End'].includes(event.key)){
          event.preventDefault();focusItem(event.key==='Home'?0:event.key==='End'?systems.length-1:(index+(event.key==='ArrowDown'?1:-1)+systems.length)%systems.length);
        }
      }}>
      {systems.map(([id,label])=><li key={id} role="none"><a href={urlFor(id)} role="menuitemradio" aria-checked={value===id}>
        <span>{label}</span>{value===id&&<Check size={15} aria-hidden="true"/>}
      </a></li>)}
    </ul>}
  </div>;
}
