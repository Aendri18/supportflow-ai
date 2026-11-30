import React,{useState,useEffect,useRef} from 'react';
import {createRoot} from 'react-dom/client';
import {chat} from './api';
import {Voice} from './voice';
import './style.css';
const uid=()=>crypto.randomUUID();
function Icon({name,size=18}) {
 const paths={logo:<><path d="M3 12h4l3-7 4 14 3-7h4"/><path d="M3 5h4m10 14h4" opacity=".45"/></>,chat:<path d="M21 11.5a8.4 8.4 0 0 1-8.5 8.5H4l2.5-4A8.5 8.5 0 1 1 21 11.5Z"/>,plus:<path d="M12 5v14M5 12h14"/>,activity:<path d="M3 12h4l3-7 4 14 3-7h4"/>,shield:<><path d="m12 3 8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6l8-3Z"/><path d="m9 12 2 2 4-4"/></>,refund:<><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 9h18m-7 5h-5m2-2-2 2 2 2"/></>,key:<><circle cx="8" cy="9" r="4"/><path d="m11 12 9 9m-4-4 3-3m-6 0 3-3"/></>,arrow:<path d="M5 12h14m-6-6 6 6-6 6"/>,chevron:<path d="m9 6 6 6-6 6"/>,panel:<><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M14 4v16"/></>,mic:<><rect x="9" y="3" width="6" height="12" rx="3"/><path d="M5 11v1a7 7 0 0 0 14 0v-1M12 19v3m-3 0h6"/></>,stop:<rect x="6" y="6" width="12" height="12" rx="2"/>,user:<><circle cx="12" cy="8" r="3"/><path d="M5 20v-2a7 7 0 0 1 14 0v2"/></>,send:<path d="m4 4 17 8-17 8 3-8-3-8Zm3 8h14"/>,close:<path d="m6 6 12 12M18 6 6 18"/>,info:<><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/></>,alert:<><path d="m12 3 10 18H2L12 3Z"/><path d="M12 9v4m0 4h.01"/></>,check:<path d="m5 12 4 4L19 6"/>,clock:<><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,file:<><rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6m-6 4h6m-6 4h4"/></>};
 return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>;
}
function App(){
 const [voiceAvailable,setVoiceAvailable]=useState(false);
 const [mode,setMode]=useState('loading'),[code,setCode]=useState(''),[requiresCode,setRequiresCode]=useState(false),[session,setSession]=useState(uid),[messages,setMessages]=useState([]),[input,setInput]=useState(''),[events,setEvents]=useState([]),[metrics,setMetrics]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[drawer,setDrawer]=useState(true),[voiceOn,setVoiceOn]=useState(false),[partial,setPartial]=useState(''),[level,setLevel]=useState(0),[simulate,setSimulate]=useState(false);
 const voice=useRef(null),current=useRef(null),bottom=useRef(null),latest=useRef({});latest.current={session,code,simulate};
 useEffect(()=>{fetch('/api/health').then(r=>r.json()).then(d=>{setMode(d.mode);setVoiceAvailable(d.voice_available??d.mode==='live');setRequiresCode(d.access_required);}).catch(()=>{setMode('offline');setError('Backend is unreachable. Start FastAPI on port 8000.');});return()=>voice.current?.stop();},[]);
 useEffect(()=>{bottom.current?.scrollIntoView({behavior:'smooth'});},[messages]);
 function interrupt(){current.current?.abort();voice.current?.interrupt();setBusy(false);}
 async function send(text,spoken=false){text=text.trim();if(!text)return;interrupt();const abort=new AbortController();current.current=abort;const id=uid();setInput('');setError('');setBusy(true);setEvents([]);setMetrics(null);setMessages(old=>[...old,{id:uid(),role:'user',text:text.replace(/(CUST-00[123]\s+(?:PIN\s*)?)\d{4}/gi,'$1••••')},{id,role:'assistant',text:''}]);let answer='',failed=false;
  try{await chat({session_id:latest.current.session,message:text,simulate:latest.current.simulate},latest.current.code,abort.signal,e=>{if(abort.signal.aborted)return;if(e.type==='delta'){answer+=e.text;setMessages(old=>old.map(m=>m.id===id?{...m,text:answer}:m));}else if(e.type==='metrics')setMetrics(e);else if(e.type==='error'){failed=true;setError(e.message);}else if(e.type==='tool'||e.type==='prompt')setEvents(old=>[...old,e]);});if(spoken&&!abort.signal.aborted&&!failed)voice.current?.speak(answer,latest.current.code);}
  catch(e){if(e.name!=='AbortError'){setError(e.message);failed=true;}}
  finally{if(current.current===abort)setBusy(false);if(!answer)setMessages(old=>old.map(m=>m.id===id?{...m,text:abort.signal.aborted?'Interrupted.':'No response — see status above.'}:m));}
 }
 async function toggleVoice(){if(voiceOn){voice.current?.stop();setVoiceOn(false);setPartial('');return;}if(!voiceAvailable){setError('Voice provider is not configured yet. Use text chat.');return;}setError('');const v=new Voice({onPartial:setPartial,onFinal:t=>send(t,true),onLevel:setLevel,onError:m=>{setError(m);if(/disconnected|timed out/i.test(m))setVoiceOn(false);},onInterrupt:interrupt});voice.current=v;try{await v.start(code);setVoiceOn(true);}catch(e){v.stop();setError(e.message);}}
 function reset(){interrupt();voice.current?.stop();setVoiceOn(false);setSession(uid());setMessages([]);setEvents([]);setMetrics(null);setError('');setPartial('');}
 const scenarios = [
  {icon:'shield', title:'Verify a customer', detail:'Demo account · CUST-002', text:'CUST-002 PIN 1234'},
  {icon:'refund', title:'Review a refund', detail:'Duplicate $75 payment', text:'Refund my duplicate $75 payment'},
  {icon:'key', title:'Troubleshoot access', detail:'Password reset instructions', text:'How do I reset my password?'},
  {icon:'arrow', title:'Test an escalation', detail:'Unsupported knowledge request', text:'What is the capital of Mars?'}
 ];
 const metricItems = [
  ['Latency', metrics ? `${metrics.latency_ms} ms` : '—'],
  ['First text', metrics?.first_text_ms != null ? `${metrics.first_text_ms} ms` : '—'],
  ['Similarity', metrics?.score != null ? metrics.score.toFixed(3) : '—'],
  ['LLM tokens', metrics ? metrics.input_tokens + metrics.output_tokens : '—'],
  ['Embedding tokens', metrics?.embedding_tokens ?? '—'],
  ['Est. text API cost', metrics?.estimated_cost != null ? `$${metrics.estimated_cost.toFixed(5)}` : '—']
 ];
 return (
  <div className="app">
   <nav className="sidebar" aria-label="Workspace">
    <div className="brand"><div className="mark"><Icon name="logo" size={23}/></div><div><strong>supportflow<span>.</span></strong><small>Support workspace</small></div></div>
    <div className="nav-section"><span className="nav-label">WORKSPACE</span><div className="nav-current"><Icon name="chat"/> Conversation <span className="nav-active"/></div><button className="nav-button" onClick={reset}><Icon name="plus"/> New session</button><button className="nav-button" onClick={()=>setDrawer(!drawer)}><Icon name="activity"/> {drawer?'Hide':'Show'} inspector</button></div>
    <div className="nav-section scenario-nav"><span className="nav-label">DEMO SCENARIOS</span>{scenarios.map(item=><button className="nav-button" key={item.title} onClick={()=>send(item.text)}><Icon name={item.icon}/>{item.title}</button>)}</div>
    <div className="sidebar-bottom"><div className="sandbox-icon"><Icon name="shield"/></div><div><strong>Sandbox environment</strong><small>Fictional accounts only</small></div></div>
   </nav>
   <div className="workspace">
    <header className="topbar"><div className="breadcrumb"><span className="mobile-brand">supportflow.</span><span className="crumb-root">Workspace</span><Icon name="chevron" size={13}/><strong>Conversation</strong></div><div className="header-actions"><span className={'mode '+mode}><i/>{mode==='live'?'Live API':mode==='loading'?'Connecting':'Offline preview'}</span><button className="secondary new-session" aria-label="New session" onClick={reset}><Icon name="plus"/> <span>New session</span></button><button className={'secondary inspector-toggle '+(drawer?'selected':'')} onClick={()=>setDrawer(!drawer)} aria-pressed={drawer} aria-label={drawer?'Hide inspector':'Show inspector'}><Icon name="panel"/> <span>Inspector</span></button></div></header>
    {mode==='offline'&&<div className="banner"><Icon name="info"/> Offline preview · rule-based routing and lexical retrieval. Configure an API key for semantic search and voice.</div>}
    {requiresCode&&<div className="banner access-banner"><Icon name="shield"/><label htmlFor="access-code">Demo access code</label><input id="access-code" type="password" value={code} onChange={e=>setCode(e.target.value)} placeholder="Enter access code"/></div>}
    <main className={drawer?'layout':'layout single'}>
     <section className="chat" aria-label="Conversation">
      <div className="section-head"><div className="agent-heading"><div className="agent-avatar"><Icon name="logo" size={21}/></div><div><h2>Support assistant</h2><small><span className="tiny-dot"/> {voiceOn?'Voice session':'Chat session'} <span className="dot-separator">·</span> {busy?'Processing request':'Ready for inquiries'}</small></div></div><button className={voiceOn?'danger voice-button':'secondary voice-button'} onClick={toggleVoice}><Icon name={voiceOn?'stop':'mic'}/>{voiceOn?'Stop voice':'Start voice'}</button></div>
      {voiceOn&&<div className="voice"><div className="wave" aria-hidden="true">{Array.from({length:30},(_,i)=><i key={i} style={{height:Math.max(4,Math.min(32,4+level*450*(.5+.5*Math.sin(i*1.7))))}}/>)}</div><div className="voice-copy"><strong>Microphone active</strong><span>{partial||'Listening… speak naturally to interrupt'}</span></div><button className="secondary" onClick={()=>voice.current?.commit()}>Finish turn</button></div>}
      <div className="messages" aria-live="polite">
       {!messages.length&&<div className="welcome"><div className="welcome-inner"><div className="welcome-mark"><Icon name="logo" size={31}/></div><span className="eyebrow">CUSTOMER SUPPORT</span><h2>How can we help?</h2><p>Ask about your subscription, billing or account access. The assistant checks support policies and verifies eligibility before taking action.</p><div className="scenario-heading"><span>TRY A SCENARIO</span><span>4 examples</span></div><div className="examples">{scenarios.map(item=><button key={item.title} onClick={()=>send(item.text)}><span className="example-icon"><Icon name={item.icon} size={19}/></span><span className="example-copy"><strong>{item.title}</strong><small>{item.detail}</small></span><Icon name="arrow" size={15}/></button>)}</div><div className="welcome-note"><Icon name="shield" size={14}/> All account actions are simulated. No real money is moved.</div></div></div>}
       {messages.length>0&&<div className="conversation-label"><span/> Session conversation <span/></div>}
       {messages.map(m=><article key={m.id} className={'message '+m.role}><div className="message-avatar"><Icon name={m.role==='user'?'user':'logo'} size={17}/></div><div className="message-content"><div className="message-meta">{m.role==='user'?'You':'Support assistant'}</div><div className="message-body">{m.text?<p>{m.text}</p>:<span className="working"><i/><i/><i/><span>Working…</span></span>}</div></div></article>)}<div ref={bottom}/>
      </div>
      {error&&<div className="error" role="alert"><Icon name="alert"/><span>{error}</span><button className="icon-button" aria-label="Dismiss message" onClick={()=>setError('')}><Icon name="close" size={15}/></button></div>}
      <div className="composer-area"><form onSubmit={e=>{e.preventDefault();send(input);}}><input value={input} onChange={e=>setInput(e.target.value)} placeholder="Ask about your account…" aria-label="Message"/><div className="composer-actions"><span className="enter-hint">Enter to send</span>{busy&&<button type="button" className="secondary" onClick={interrupt}><Icon name="stop" size={14}/> Stop</button>}<button className="primary send-button" disabled={!input.trim()} aria-label="Send message"><span>Send</span><Icon name="send" size={16}/></button></div></form><div className="foot"><label><input type="checkbox" checked={simulate} onChange={e=>setSimulate(e.target.checked)}/> Simulate upstream failure</label><small><Icon name="shield" size={12}/> Mock transactions only</small></div></div>
     </section>
     {drawer&&<aside className="inspector" aria-label="Observability"><div className="section-head inspector-head"><div><div className="inspector-title"><Icon name="activity" size={19}/><h2>Observability</h2></div><small>Measured request metrics</small></div><button className="icon-button" onClick={()=>setDrawer(false)} aria-label="Close inspector"><Icon name="close"/></button></div><div className="inspector-scroll"><div className="inspector-section"><div className="panel-label"><span>REQUEST METRICS</span><span className="live-label"><i/>{busy?'Running':metrics?'Complete':'Idle'}</span></div><div className="metrics">{metricItems.map(([k,v])=><div key={k}><small>{k}</small><strong>{v}</strong></div>)}</div><p className="note">Unknown values are shown as —. Estimated text cost excludes speech charges.</p></div><div className="inspector-section trace-section"><div className="panel-label"><span>EXECUTION TRACE</span><span>{events.length} events</span></div>{!events.length&&<div className="trace-empty"><Icon name="activity" size={25}/><strong>No activity yet</strong><p>Send a message to inspect tool calls, retrieval and policy decisions.</p></div>}{events.map((e,i)=><details key={i} className={'trace '+(e.status||'')} ><summary><span className="trace-icon"><Icon name={e.status==='completed'?'check':e.status==='started'?'clock':e.status==='failed'?'alert':'file'} size={14}/></span><span className="trace-title"><strong>{e.name||'Redacted prompt'}</strong><small>{e.status||e.mode}{e.ms!=null?` · ${e.ms} ms`:''}</small></span><Icon name="chevron" size={13}/></summary><pre>{JSON.stringify(Object.fromEntries(Object.entries(e).filter(([k])=>!['type','name','status','ms','mode'].includes(k))),null,2)}</pre></details>)}</div></div><div className="inspector-footer"><Icon name="shield" size={13}/> Redacted application traces</div></aside>}
    </main>
   </div>
  </div>
 );
}
createRoot(document.getElementById('root')).render(<App/>);
