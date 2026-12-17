function ring(c,t,hot=false,y=50){
 c.save();c.translate(56,y);
 const glow=hot?'#c18bff':'#8142cf',white=hot?'#ebd5ff':'#b696f8';
 function dot(x,y,w,h,color){c.fillStyle=color;c.fillRect(Math.round(x),Math.round(y),w,h)}
 function disc(rx,ry,color){
  for(let i=-ry;i<=ry;i++){
   let w=Math.round(rx*Math.sqrt(1-i*i/(ry+.35)**2));dot(-w,i,w*2+1,1,color)
  }
 }
 disc(53,15,glow+'25');disc(50,13,'#0c0415');disc(48,12,glow);
 disc(46,11,'#210c37');disc(41,9,white);disc(39,8,'#421a6b');disc(36,7,'#030106');
 for(let i=0;i<64;i++){
  let a=i*Math.PI/32+t*.78;
  if(i%4<3)dot(44*Math.cos(a)-1,10*Math.sin(a),3,i%4===0?2:1,i%4?glow:white)
  if(i%8<5)dot(30*Math.cos(a*1-4*t),5*Math.sin(a-4*t),2,1,glow)
 }
 for(let i=0;i<12;i++){
  let h=(t*14+i*13)%28;
  dot(38*Math.sin(i*4),-h-4,1,h<9?5:2,h<15?white:glow+'88')
 }
 c.restore()
}
// The sheet has uneven gutters. Each pose is anchored at the feet, with
// the same scale for the upright and seated frames.
const detectiveSheet = new Image();
detectiveSheet.src='detective.png';
const artworkReady=detectiveSheet.decode();
const poses=[
 [59,0,310,410,217,403], [456,0,341,410,615,403], [841,0,382,410,1043,403],
 [54,415,320,415,214,820], [459,415,320,415,615,820], [877,415,334,415,1043,809],
 [30,834,347,412,214,1228], [439,834,346,412,614,1224], [875,834,349,412,1034,1236]
];
const tiles=[];
function sprite(index){
 if(tiles[index])return tiles[index];
 const tile=document.createElement('canvas');
 tile.width=112;tile.height=100;
 const brush=tile.getContext('2d');
 brush.imageSmoothingQuality='high';
 const [x,y,w,h,cx,bottom]=poses[index];
 brush.drawImage(detectiveSheet,x,y,w,h,Math.round(56+(x-cx)/5),Math.round(84+(y-bottom)/5),Math.round(w/5),Math.round(h/5));
 return tiles[index]=tile
}
function drawCat(c,a,t,p=0,flip=false){
 c.clearRect(0,0,112,100);
 if(a==='hidden')return;
 if(a==='gate')return ring(c,t,t>=1);
 if(!detectiveSheet.naturalWidth)return;
 const transit=['hide','wake','portal'].includes(a);
 if(transit)ring(c,t,false,84);
 let tile=0,dx=0,dy=0;
 const beat=Math.floor(t*4)%4;
 switch(a){
  case 'carry':tile=5;break;
  case 'jump':tile=6;dy=-Math.round(4*Math.sin(Math.PI*p));break;
  case 'hang':case 'fall':tile=6;break;
  case 'nap':tile=7;break;
  case 'sleepCarry':{
   tile=7;
   for(let i=0;i<2;i++){
    const phase=(t/2+i/2)%1;
    const x=77+Math.round(9*phase),y=48-Math.round(31*phase);
    c.save();c.globalAlpha=Math.sin(phase*Math.PI);
    for(const [color,offset] of [['#311952',1],['#f6ecff',0]]){
     c.fillStyle=color;
     for(const [u,v] of [[0,0],[1,0],[2,0],[3,0],[2,1],[1,2],[0,3],[1,3],[2,3],[3,3]])
      c.fillRect(x+2*u,y+2*v+offset,2,2)
    }
    c.restore()
   }
   break
  }
  case 'land':tile=0;break;
  case 'listen':case 'scratch':case 'love':tile=8;break;
  case 'inspect':tile=2;break;
  case 'wave':case 'point':case 'speak':tile=1;break;
  case 'climb':tile=beat%2?6:5;break;
  case 'run':tile=[3,4,0,4][beat];flip=!flip;break;
  case 'dance':tile=beat%2?1:5;flip=beat>=2;dx=beat>=2?4:-4;break
 }
 c.save();
 if(a==='land'){
  // Cushion the landing while keeping the paws planted.
  const squash=.055*Math.sin(Math.PI*p);
  c.translate(56,84);c.scale(1+squash/2,1-squash);c.translate(-56,-84)
 }
 if(transit){
  c.beginPath();c.rect(0,0,112,85);c.clip();
  const depth=a==='wake'?(1-p)**2:a==='hide'?p*p:Math.sin(p*Math.PI)**2;
  dy=Math.round(depth*86)
 }
 c.translate(dx+(flip?112:0),dy);
 if(flip)c.scale(-1,1);
 if(c.canvas.id==='pet'){
  const [x,y,w,h,cx,bottom]=poses[tile];
  c.imageSmoothingQuality='high';
  c.drawImage(detectiveSheet,x,y,w,h,56+(x-cx)/5,84+(y-bottom)/5,w/5,h/5)
 }else c.drawImage(sprite(tile),0,0);
 c.restore()
}
