'use strict';
const fs=require('node:fs'),path=require('node:path');
const MAX_FILES=5,MAX_BYTES=262144,MAX_EVENTS=512;
const EVENTS=Object.freeze({MAIN_LOG_ERROR:'error',MAIN_LOG_WARN:'warn',APP_STARTUP_FATAL:'fatal'});
let directory,events=0,installed=false,writing=false;
function record(event){
 if(writing||!directory||!Object.prototype.hasOwnProperty.call(EVENTS,event)||events>=MAX_EVENTS)return false;
 writing=true;let fd;
 try{
  const line=Buffer.from(JSON.stringify({at:new Date().toISOString(),level:EVENTS[event],event})+'\n'),current=path.join(directory,'main.jsonl');
  fs.mkdirSync(directory,{recursive:true,mode:0o700});const ds=fs.lstatSync(directory);if(!ds.isDirectory()||ds.isSymbolicLink())return false;fs.chmodSync(directory,0o700);
  if(fs.existsSync(current)){const st=fs.lstatSync(current);if(!st.isFile()||st.isSymbolicLink())return false;fs.chmodSync(current,0o600);if(st.size+line.length>MAX_BYTES)for(let i=MAX_FILES-1;i>=1;i--){const from=path.join(directory,i===1?'main.jsonl':'main.'+(i-1)+'.jsonl'),to=path.join(directory,'main.'+i+'.jsonl');if(fs.existsSync(to))fs.unlinkSync(to);if(fs.existsSync(from))fs.renameSync(from,to)}}
  fd=fs.openSync(current,fs.constants.O_WRONLY|fs.constants.O_APPEND|fs.constants.O_CREAT|(fs.constants.O_NOFOLLOW||0),0o600);fs.writeSync(fd,line);fs.fchmodSync(fd,0o600);events++;return true;
 }catch(_){return false}finally{if(fd!==undefined)try{fs.closeSync(fd)}catch(_){}writing=false}
}
function install(target){if(installed||typeof target!=='string'||!target||!path.isAbsolute(target))return false;directory=target;installed=true;for(const [method,event]of[['error','MAIN_LOG_ERROR'],['warn','MAIN_LOG_WARN']]){const original=console[method].bind(console);console[method]=(...args)=>{record(event);return original(...args)}}return true}
module.exports=Object.freeze({install,record});
