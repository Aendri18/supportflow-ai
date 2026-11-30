export const auth = code => ({'Content-Type':'application/json','X-Demo-Code':code||''});
export async function chat(body,code,signal,onEvent){
 const res=await fetch('/api/chat',{method:'POST',headers:auth(code),body:JSON.stringify(body),signal});
 if(!res.ok)throw Error(`Request failed (${res.status}). Check access code or retry.`);
 const reader=res.body.getReader(), decoder=new TextDecoder();let buffer='';
 try{while(true){const {done,value}=await reader.read();if(done)break;buffer+=decoder.decode(value,{stream:true});let i;while((i=buffer.indexOf('\n\n'))>=0){const line=buffer.slice(0,i);buffer=buffer.slice(i+2);if(line.startsWith('data: '))onEvent(JSON.parse(line.slice(6)));}}}finally{reader.releaseLock();}
}
