const API = import.meta.env.VITE_API_URL?.replace(/\/$/,'') || (import.meta.env.DEV && import.meta.env.VITE_USE_API === 'true' ? '/api' : '');
export const live = !!API;
const read=(key,fallback)=>{try{return JSON.parse(localStorage.getItem((live?'hk_live_':'hk_demo_')+key))??fallback}catch{return fallback}};
const write=(key,value)=>{localStorage.setItem((live?'hk_live_':'hk_demo_')+key,JSON.stringify(value));return value};
export const store={read,write};
export async function request(path,options={}){
  const token=read('token',null);
  const r=await fetch(API+path,{...options,headers:{'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{}),...options.headers}});
  if(!r.ok){let body;try{body=await r.json()}catch{};throw Error(typeof body?.detail==='string'?body.detail:'Request failed. Please try again.')}
  return r.json();
}
export async function catalog(){if(live)return request('/services');let data=read('services',null);if(!data){const r=await fetch('/catalog.json');data=await r.json();write('services',data)}return data.filter(s=>s.active)}
export async function signIn(form,signup=false){if(live){let res=await request('/auth/'+(signup?'register':'login'),{method:'POST',body:JSON.stringify(form)});write('token',res.access_token);return write('user',res.user)}return write('user',{name:form.name||form.email.split('@')[0],email:form.email,role:'customer'})}
export async function listBookings(role='customer'){if(live)return request(role==='admin'?'/admin/bookings':role==='professional'?'/professional/bookings':'/bookings');const user=read('user',null);return read('bookings',[]).filter(x=>role==='admin'||(role==='professional'?(x.provider===user?.name||x.provider===user?.email):x.email===user?.email))}
export async function book(data){if(live)return request('/bookings',{method:'POST',body:JSON.stringify(data)});const all=read('bookings',[]);const services=read('services',[]);const user=read('user',null);const items=data.items.map(x=>{const s=services.find(z=>z.id===x.service_id);return {service_id:s.id,name:s.name,quantity:x.quantity,price:s.price}});const b={...data,id:Date.now(),items,total:items.reduce((a,x)=>a+x.price*x.quantity,0)+49,status:'confirmed',customer:user.name,email:user.email,provider:null,created_at:new Date().toISOString()};write('bookings',[b,...all]);return b}
export async function updateBooking(id,changes,role='customer'){if(live)return request((role==='admin'?'/admin/bookings/':role==='professional'?'/professional/bookings/':'/bookings/')+id,{method:'PATCH',body:JSON.stringify(changes)});let b;write('bookings',read('bookings',[]).map(x=>x.id===id?(b={...x,...changes}):x));return b}
export async function allServices(){return live?request('/admin/services'):read('services',[])}
export async function saveService(s){if(live)return request('/admin/services'+(s.id?'/'+s.id:''),{method:s.id?'PATCH':'POST',body:JSON.stringify(s)});const all=read('services',[]);let result={...s,id:s.id||Date.now()};write('services',s.id?all.map(a=>a.id===s.id?result:a):[...all,result]);return result}
export async function addReview(id,rating,comment){if(live)return request('/bookings/'+id+'/review',{method:'POST',body:JSON.stringify({rating,comment})});return updateBooking(id,{review:{rating,comment}})}
