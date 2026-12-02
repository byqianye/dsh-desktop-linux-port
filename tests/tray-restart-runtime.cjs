const vm=require('node:vm');const assert=require('node:assert/strict');const fs=require('node:fs');
// 这个用例跑的是"补丁后的真实字节"，不是测试自己拼的样本文本：
// 从 main.js 里切出 DesktopTray 类体与托盘构造实参，塞进 vm，然后真的点菜单项。
const source=JSON.parse(fs.readFileSync(0,'utf8')).main;

/** 取 from 之后第一对配对花括号之间的内容（含括号）。 */
function balanced(from,label){
  const start=source.indexOf(from);
  assert.notEqual(start,-1,'找不到锚点: '+label);
  let i=source.indexOf('{',start);
  assert.notEqual(i,-1,'找不到左括号: '+label);
  let depth=0;
  for(let p=i;p<source.length;p++){
    const c=source[p];
    if(c==='{')depth++;
    else if(c==='}'){depth--;if(depth===0)return source.slice(i,p+1);}
  }
  throw new Error('括号未闭合: '+label);
}
function sliceTo(from,until,label){
  const start=source.indexOf(from);
  assert.notEqual(start,-1,'找不到锚点: '+label);
  const end=source.indexOf(until,start);
  assert.notEqual(end,-1,'找不到结束锚点: '+label);
  return source.slice(start,end+until.length);
}

const classSrc=sliceTo('var DesktopTray = class {','};','DesktopTray 类');
const optionsObj=balanced('tray = new DesktopTray({','托盘构造实参');

function harness(messages){
  const calls=[];
  const state={template:null,menu:null,quitting:false,restartAfterQuit:false};
  const Menu={buildFromTemplate:(t)=>{state.template=t;return t;}};
  const Tray=class{ on(){} setToolTip(){} setContextMenu(t){state.menu=t;} destroy(){calls.push('destroy');} };
  const nativeImage={createFromPath:()=>({})};
  const app={relaunch(){calls.push('relaunch');},quit(){calls.push('quit');}};
  const context={
    console,Menu,Tray,nativeImage,app,
    process:{platform:'linux'},
    trayIconPath:'/tmp/tray.png',
    focusPrimaryWindow(){calls.push('focus');},
    currentDesktopLocale:()=>({messages}),
    quitting:false,
    restartAfterQuit:false,
    skipQuitConfirmation:false,
    quitWithoutConfirmation(){context.skipQuitConfirmation=true;app.quit();},
  };
  vm.createContext(context);
  vm.runInContext(classSrc+'\nglobalThis.__tray = new DesktopTray('+optionsObj+');\nglobalThis.__tray.relabel();',context);
  return {calls,context,state};
}

const zh={aboutProduct:'DeepSeek Harness',openApplication:'打开 DeepSeek Harness',quitApplication:'退出 DeepSeek Harness',restartApplication:'重启'};
const en={aboutProduct:'DeepSeek Harness',openApplication:'Open DeepSeek Harness',quitApplication:'Quit DeepSeek Harness',restartApplication:'Restart'};

for(const [name,messages,expected] of [['zh',zh,'重启 DeepSeek Harness'],['en',en,'Restart DeepSeek Harness']]){
  const h=harness(messages);
  const t=h.state.template;
  assert.notEqual(t,null,name+': 菜单没有被设置');
  assert.equal(t.length,4,name+': 菜单项数量');
  assert.deepEqual(Array.from(t,i=>i.type||'item'),['item','separator','item','item'],name+': 菜单顺序');
  assert.equal(t[0].label,messages.openApplication,name+': 打开项');
  assert.equal(t[2].label,expected,name+': 重启项文案');
  assert.equal(t[3].label,messages.quitApplication,name+': 退出项');
  // 重启先进入普通 quit 确认；此时不得安排 relaunch 或跳过确认
  t[2].click();
  assert.deepEqual(h.calls,['quit'],name+': 重启点击只发起普通退出确认流程');
  assert.equal(h.context.skipQuitConfirmation,false,name+': 重启不得跳过退出确认');
  assert.equal(h.context.restartAfterQuit,true,name+': 重启意图等待确认后的清理阶段');
  // 已在退出流程中再点，不得再拉一次进程
  h.calls.length=0;h.context.quitting=true;t[2].click();
  assert.deepEqual(h.calls,[],name+': quitting 状态下重启应无动作');
  // 退出项仍是原来的 app.quit，不带 relaunch
  h.calls.length=0;h.context.quitting=false;t[3].click();
  assert.deepEqual(h.calls,['quit'],name+': 退出项只 quit');
  // 打开项仍走 focusPrimaryWindow
  h.calls.length=0;t[0].click();
  assert.deepEqual(h.calls,['focus'],name+': 打开项');
}
console.log('tray restart runtime ok');
