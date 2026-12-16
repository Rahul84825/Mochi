const world=document.querySelector('#world'), sky=world.getContext('2d');
function landscape(){
  let seed=867;
  function rand(){seed=(seed*16807)%2147483647;return seed/2147483647}
  const h=world.height=360,w=world.width=Math.round(innerWidth/innerHeight*h);
  function box(x,y,a,b,color){
    sky.fillStyle=color;sky.fillRect(Math.round(x),Math.round(y),Math.ceil(a),Math.ceil(b))
  }
  function gradient(top,bottom,colors){
    const g=sky.createLinearGradient(0,top,0,bottom);
    colors.forEach((c,i)=>g.addColorStop(i/(colors.length-1),c));
    box(0,top,w,bottom-top,g)
  }
  function halo(x,y,r,color){
    const g=sky.createRadialGradient(x,y,0,x,y,r);
    g.addColorStop(0,color);g.addColorStop(1,'#ffffff00');box(x-r,y-r,r*2,r*2,g)
  }
  gradient(0,218,['#10102e','#242057','#4e3692','#9662ce','#f294c2','#ffce9b']);
  for(let i=0;i<w*.68;i++){
    let x=rand()*w,y=rand()*163;
    box(x,y,1,1,'rgba(255,237,248,'+(.17+rand()*.8)+')');
    if(rand()<.055){halo(x,y,6,'#ffcfff5c');box(x-1,y,3,1,'#fff5d8');box(x,y-2,1,5,'#fff5d8')}
  }
  const mx=Math.floor(w*.77),my=76;
  halo(mx,my,58,'#ffe3bb55');
  for(let y=-16;y<=16;y++)for(let x=-16;x<=16;x++){
    if(x*x+y*y<=265&&(x-7)**2+(y+5)**2>216)box(mx+x,my+y,1,1,y>9?'#ffcc96':'#fff1bb')
  }
  for(let i=0;i<3;i++){
    let x=[.19,.66,.39][i]*w,y=[79,118,40][i];
    for(let j=0;j<29;j++)box(x+j,y-j*.43,2,1,'rgba(255,220,244,'+(.9-j/32)+')')
  }
  for(let k=0;k<19;k++){
    let x=rand()*w,y=105+rand()*69;
    for(let i=0;i<15;i++){
      const a=x+rand()*81-40,b=y+rand()*7;
      box(a,b,9+rand()*40,1+rand()*2,'#f9aed42e')
    }
  }
  function pine(x,y,size,color){
    box(x,y-size,Math.max(1,size*.05),size,color);
    for(let j=0;j<size*.92;j++){
      let radius=(j/size*.16+.012)*size*(.67+(j%7)/16)*(.8+rand()*.48);
      box(x-radius,y-size+j,2*radius+1,1,color)
    }
  }
  function ridge(y,amp,color,trees,offset){
    let rough=0;
    for(let x=0;x<w;x++){
      rough=rough*.94+rand()*2-1;
      let edge=Math.abs(x/w-.5)*2;
      let height=y-amp*edge**1.6+Math.sin(x*.035+offset)*8+Math.sin(x*.097)*3+rough;
      box(x,height,1,219-height,color);
      if(trees&&rand()<.29)pine(x,height+2,3+rand()*trees*edge,color)
    }
  }
  ridge(191,46,'#9f589c',0,2);ridge(202,47,'#68418d',12,4);ridge(213,31,'#382864',30,6);
  gradient(216,305,['#e590c7','#8350ab','#302564','#181731']);
  for(let i=0;i<w*1.5;i++)box(rand()*w,216+rand()*65,2+rand()*22,1,rand()>.5?'#ffb7d14d':'#38226145');
  for(let i=0;i<80;i++)box(mx-9+(rand()-.5)*34,216+rand()*34,rand()*19,1,'#ffdca97a');
  for(let side of [0,1])for(let i=0;i<55;i++){
    let x=rand()**2*w*.235;
    pine(side?w-x:x,259+rand()*25,(1-x/(w*.27))*(45+rand()*106),'#1b173e')
  }
  const floor=innerHeight<=620?201:212;
  for(let x=0;x<w;x++){
    const y=floor+6+Math.min(45,Math.max(0,Math.abs(x-w/2)-43)*.36)+Math.sin(x*.073)*1.6;
    box(x,y,1,h-y,'#15112e');box(x,y,1,3+rand()*6,'#48316a');box(x,y-2,1,3,'#9160a6');
    for(let j=0;j<4;j++)box(x+rand()*3,y-rand()*6,1,5,rand()<.5?'#654183':'#9660ae');
    for(let j=0;j<3;j++)box(x,y+5+rand()*18,rand()*6,1,'#31204e')
  }
  for(let i=0;i<w*.93;i++){
    let x=rand()*w,y=254+rand()*82;
    if(Math.abs(x-w/2)<w*.24)continue;
    let size=rand()*15;
    box(x,y-size,1,size,'#554182');box(x-2,y-size*.5,3,2,'#413366');
    if(rand()>.68){
      box(x-1,y-size,3,2,rand()>.5?'#aa72df':'#ed8ecd');box(x,y-size-1,1,2,'#ffd4cc')
    }
  }
  for(let i=0;i<42;i++){
    let x=rand()*w,y=177+rand()*110;
    halo(x,y,6,'#ffac695c');box(x,y,1,1,'#ffeba8')
  }
  gradient(300,360,['#110e2800','#100d25'])
}
landscape();addEventListener('resize',landscape);
