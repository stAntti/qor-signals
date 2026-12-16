(function(){
"use strict";
var $=function(q,e){return Array.prototype.slice.call((e||document).querySelectorAll(q));};
var pile=document.querySelector(".pile"),say=document.querySelector(".say p"),open=document.querySelector(".say button");
var idle=say.innerHTML,seller=0,chosen=null,kick=null,held=null,phone=matchMedia("(max-width:900px)");
var tags=$(".pile .tag").map(function(el){return {el:el,by:JSON.parse(el.dataset.by)};});

// Leads: one open card per seller, beside the list on a wide screen, under its row on a phone.
var boards=$(".panel").map(function(p){
  var board={stage:p.querySelector(".stage"),now:0};
  board.rows=$(".row",p).map(function(r){return {el:r,pick:r.querySelector(".pick"),card:r.querySelector(".card")};});
  board.rows.forEach(function(r,i){r.pick.addEventListener("click",function(){
    if(phone.matches&&board.now===i){board.now=-1;paint(board);return;}
    board.now=i;paint(board);
    if(phone.matches&&r.pick.getBoundingClientRect().top<0)r.pick.scrollIntoView();
  });});
  return board;
});
function paint(b){b.rows.forEach(function(r,i){
  var on=i===b.now;(on&&!phone.matches?b.stage:r.el).appendChild(r.card);
  r.card.hidden=!on;r.pick.setAttribute("aria-expanded",on?"true":"false");
});}
boards.forEach(paint);
phone.addEventListener("change",function(){boards.forEach(function(b){if(b.now<0)b.now=0;paint(b);});});

$(".draft button").forEach(function(b){b.addEventListener("click",function(){
  var pre=b.parentNode.querySelector("pre");
  function done(){b.textContent="Copied";setTimeout(function(){b.textContent="Copy message";},1600);}
  function old(){var r=document.createRange(),s=getSelection();r.selectNodeContents(pre);s.removeAllRanges();s.addRange(r);if(document.execCommand("copy"))done();}
  if(navigator.clipboard)navigator.clipboard.writeText(pre.textContent).then(done,old);else old();
});});

// The line under the pile explains the tag you touch.
function tell(t){
  if(!t){say.innerHTML=idle;open.hidden=true;return;}
  var r=t.by[seller],name=document.createElement("b");name.textContent=t.el.dataset.symbol+": ";
  say.textContent="";say.appendChild(name);
  say.appendChild(document.createTextNode(r.k==="lead"?r.p+" points. "+r.r:r.k==="stop"?"stopped. "+r.r:"checked, but not on this seller’s list."));
  open.hidden=r.k!=="lead";
  open.onclick=function(){
    var b=boards[seller];b.now=r.n;paint(b);
    (phone.matches?b.rows[r.n].pick:b.stage.parentNode).scrollIntoView();
  };
}
function choose(t){tags.forEach(function(x){x.el.classList.toggle("on",x===t);});chosen=t;tell(t);}
tags.forEach(function(t){
  t.el.addEventListener("click",function(){if(!t.moved)choose(t);t.moved=false;});
  t.el.addEventListener("pointerenter",function(e){if(e.pointerType==="mouse"&&!held)tell(t);});
  t.el.addEventListener("pointerleave",function(e){if(e.pointerType==="mouse"&&!held)tell(chosen);});
  t.el.addEventListener("focus",function(){if(t.el.matches(":focus-visible"))tell(t);});
});

// Seller switch: the same tokens, sorted by another rule file.
function dress(){
  var W=pile.clientWidth,small=W<700,k=small?1:Math.max(.6,Math.min(1.3,W/1440,pile.clientHeight/400)),sizes=small?[40,33,29,26,24]:[104,86,72,62,54];
  tags.forEach(function(t){
    var r=t.by[seller],fs=k*(r.k==="lead"?sizes[Math.min(r.n,4)]:r.k==="stop"?(small?22:42):(small?17:30));
    fs=Math.min(fs,W*.8/(t.el.dataset.symbol.length*.56+1.6));
    t.el.className="tag "+r.k+(t===chosen?" on":"");t.el.style.setProperty("--fs",fs.toFixed(1)+"px");
    t.el.querySelector("i").textContent=r.k==="lead"?r.p:"";
  });
}
function sell(n){
  seller=n;
  $(".switch button").forEach(function(b){b.setAttribute("aria-pressed",+b.dataset.seller===n?"true":"false");});
  $(".panel").forEach(function(p,i){p.hidden=i!==n;});
  dress();tell(chosen);if(kick)kick();
}
$(".switch button").forEach(function(b){b.addEventListener("click",function(){sell(+b.dataset.seller);});});
sell(0);

// Physics (matter.js). Without it, or with reduced motion, the tags simply stand in rows.
if(!window.Matter||matchMedia("(prefers-reduced-motion:reduce)").matches)return;
function start(){
  var M=window.Matter,B=M.Bodies,Y=M.Body,eng=M.Engine.create({enableSleeping:true,positionIterations:10}),world=eng.world;
  var W,H,walls=[],seen=true,last=0,acc=0;
  pile.classList.add("live");
  function room(){
    var w=pile.clientWidth,h=pile.clientHeight;if(w===W&&h===H)return false;var turned=w!==W;W=w;H=h;
    M.Composite.remove(world,walls);
    var o={isStatic:true,friction:.8};
    walls=[B.rectangle(W/2,H+100,W+800,200,o),B.rectangle(-100,H/2-1500,200,H+6000,o),B.rectangle(W+100,H/2-1500,200,H+6000,o)];
    M.Composite.add(world,walls);return turned;
  }
  var things=tags.concat($(".pile .dot").map(function(el){return {el:el,dot:true};}));
  function body(t,x,y,a){
    var w=t.el.offsetWidth,h=t.el.offsetHeight,o={restitution:.22,friction:.5,frictionAir:.008,density:t.dot?.0012:.001,angle:a||0,sleepThreshold:50};
    t.w=w;t.h=h;
    if(!t.dot)o.chamfer={radius:Math.min(h*.2,16)};
    t.body=t.dot?B.circle(x,y,w/2,o):B.rectangle(x,y,w,h,o);
    M.Composite.add(world,t.body);
  }
  function near(x,w){return Math.max(w/2+4,Math.min(W-w/2-4,x));}
  function rank(t){return t.dot?0:t.by[0].k==="lead"?10-t.by[0].n:1;}
  room();
  // The big ones land last, so they end up on top and stay readable.
  var y=-60;
  things.slice().sort(function(a,b){return rank(a)-rank(b);}).forEach(function(t,i){
    var w=t.el.offsetWidth;y-=t.dot?16:t.el.offsetHeight*.9;
    body(t,near(((i*.618+.13)%1)*W,w),y,((i*7)%5-2)*.09);
  });
  kick=function(){
    things.forEach(function(t,i){
      var p=t.body.position,a=t.body.angle,lead=!t.dot&&t.by[seller].k==="lead";
      M.Composite.remove(world,t.body);
      body(t,near(p.x,t.el.offsetWidth),Math.min(p.y,H-t.el.offsetHeight/2)-(lead?30:0),a);
      Y.setVelocity(t.body,{x:((i*37)%11-5)*.7,y:-(lead?10+i%3:4+i%4)*Math.sqrt(H/420)});
      Y.setAngularVelocity(t.body,((i*13)%7-3)*.012);
    });
  };
  function frame(now){
    if(!seen){last=0;return;}
    requestAnimationFrame(frame);
    acc+=Math.min(50,last?now-last:16);last=now;
    while(acc>=8.34){M.Engine.update(eng,8.33);acc-=8.34;}
    things.forEach(function(t){
      var b=t.body,p=b.position;
      if(p.y>H+60||p.x<-60||p.x>W+60){Y.setPosition(b,{x:near(p.x,t.w),y:-60});Y.setVelocity(b,{x:0,y:0});}
      t.el.style.transform="translate("+(p.x-t.w/2).toFixed(2)+"px,"+(p.y-t.h/2).toFixed(2)+"px) rotate("+b.angle.toFixed(4)+"rad)";
    });
  }
  requestAnimationFrame(frame);
  new IntersectionObserver(function(e){var v=e[e.length-1].isIntersecting;if(v&&!seen)requestAnimationFrame(frame);seen=v;}).observe(pile);
  new ResizeObserver(function(){if(room()){dress();kick();}else things.forEach(function(t){M.Sleeping.set(t.body,false);});}).observe(pile);
  // Tags right themselves while they move, so the names can be read.
  M.Events.on(eng,"beforeUpdate",function(){tags.forEach(function(t){var b=t.body;if(!b.isSleeping)Y.setAngularVelocity(b,b.angularVelocity*.985-Math.sin(b.angle)*.0032);});});

  // Drag and throw with a mouse. On touch screens a tap explains and the page still scrolls.
  var rope=null;
  function at(e){var r=pile.getBoundingClientRect();return {x:e.clientX-r.left,y:e.clientY-r.top};}
  tags.forEach(function(t){t.el.addEventListener("pointerdown",function(e){
    t.moved=false;if(e.pointerType!=="mouse"||e.button)return;
    var p=at(e),b=t.body;held={t:t,x:e.clientX,y:e.clientY};M.Sleeping.set(b,false);pile.classList.add("held");tell(t);
    rope=M.Constraint.create({pointA:p,bodyB:b,pointB:{x:p.x-b.position.x,y:p.y-b.position.y},stiffness:.12,damping:.08,length:0});
    M.Composite.add(world,rope);
  });});
  addEventListener("pointermove",function(e){
    if(!held)return;var p=at(e);
    rope.pointA={x:Math.max(4,Math.min(W-4,p.x)),y:Math.min(H-4,p.y)};M.Sleeping.set(held.t.body,false);
    if(Math.hypot(e.clientX-held.x,e.clientY-held.y)>6)held.t.moved=true;
  });
  function drop(){
    if(!held)return;var t=held.t;M.Composite.remove(world,rope);held=null;pile.classList.remove("held");
    things.forEach(function(x){M.Sleeping.set(x.body,false);});if(t.moved)tell(chosen);
  }
  addEventListener("pointerup",drop);addEventListener("pointercancel",drop);addEventListener("blur",drop);
}
var fonts=document.fonts?document.fonts.ready:Promise.resolve();
Promise.race([fonts,new Promise(function(r){setTimeout(r,1500);})]).then(function(){dress();start();});
})();
