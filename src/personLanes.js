// Keep each person's original declarations together, in their existing order.
export function personLanes(entries){
  const groups=new Map();
  for(const entry of entries){
    if(!groups.has(entry.person_id))groups.set(entry.person_id,{personId:entry.person_id,entries:[]});
    groups.get(entry.person_id).entries.push(entry);
  }
  let row=0;
  return [...groups.values()].map(group=>{
    const startRow=row,rows=group.entries.length;row+=rows;
    return {...group,startRow,rows};
  });
}
