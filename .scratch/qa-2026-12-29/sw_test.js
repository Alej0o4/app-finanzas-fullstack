const fs=require('fs'),vm=require('vm');
const h={},abiertas=[],foco=[];
const ventana={url:'https://app/settings',focus(){foco.push(this.url)},navigate(u){abiertas.push('nav '+u)}};
let lista=[];
const self={addEventListener:(n,f)=>h[n]=f,registration:{showNotification:(t,o)=>{self.ultima=o;return Promise.resolve()}},
  clients:{matchAll:async()=>lista,openWindow:async u=>abiertas.push(u)},location:{origin:'https://app'}};
vm.runInNewContext(fs.readFileSync(process.argv[2],'utf8'),{self,caches:{},URL,fetch:null});
(async()=>{
  let p;const w=x=>p=x;
  h.push({data:{json:()=>({title:'Tu resumen semanal',body:'x',url:'/'})},waitUntil:w});await p;
  console.log('opciones de la notificacion:',JSON.stringify(self.ultima));
  h.notificationclick({notification:{close(){},data:self.ultima.data},waitUntil:w});await p;
  console.log('app cerrada, clic en resumen semanal ->',abiertas);
  lista=[ventana];abiertas.length=0;
  h.notificationclick({notification:{close(){}},waitUntil:w});await p;
  console.log('app abierta en /settings, clic ->',{foco,navegaciones:abiertas});
})();
