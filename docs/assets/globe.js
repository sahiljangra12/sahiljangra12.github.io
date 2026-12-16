// Orthographic globe. Land mask derived from public-domain Natural Earth 1:110m land polygons.
(() => {
  const sites = [
    ['Baltimore',39.29,-76.61,'Street tree cooling','/research/street-trees/'],
    ['Haryana',29.05,76.4,'Krishi Mitra','/research/krishi-mitra-haryana/'],
    ['India',20.6,78.9,'SDG Explorer','/research/sdg-explorer-india/'],
    ['China',35.8,104.2,'Solar policy replication','https://github.com/sahiljangra12/China-SolarPolicy-Replication'],
    ['Global',0,20,'Planetary boundaries','/research/planetary-boundaries/']
  ];
  const canvas=$('canvas'), ctx=canvas.getContext('2d');
  const rad=Math.PI/180, {sin,cos}=Math, tilt=26*rad;
  let lon=-52, active=0, animation, drag;
  const land=[], pins=[], tabs=[];
  function select(index) {
    active=index;
    const [name,lat,lng,title,url]=sites[index];
    $('#place').textContent=name+' · '+title+' ↗︎';
    $('#place').href=url;
    tabs.forEach((b,i)=>b.setAttribute('aria-pressed',i===index));
    cancelAnimationFrame(animation);
    const start=lon, change=((lng+18-start)%360+540)%360-180;
    const t0=performance.now();
    function step(t) {
      const x=matchMedia('(prefers-reduced-motion: reduce)').matches?1:Math.min(1,(t-t0)/660);
      lon=start+change*(1-(1-x)**3);
      paint();
      if (x<1) animation=requestAnimationFrame(step);
    }
    animation=requestAnimationFrame(step);
  }
  sites.forEach(([name],i) => {
    const tab=document.createElement('button');
    tab.textContent=name;
    tab.onclick=()=>select(i);
    tab.setAttribute('aria-pressed',i===0);
    $('#places').append(tab);
    tabs.push(tab);
    if (name==='Global') return;
    const pin=document.createElement('button');
    pin.setAttribute('aria-label','Show research in '+name);
    pin.onclick=tab.onclick;
    $('#pins').append(pin);
    pins.push(pin);
  });
  const image=new Image();
  image.onload=()=>{
    const mask=document.createElement('canvas');
    mask.width=image.width;mask.height=image.height;
    const m=mask.getContext('2d');
    m.drawImage(image,0,0);
    const data=m.getImageData(0,0,mask.width,mask.height).data;
    for(let lat=-88;lat<89;lat+=1.08){
      for(let lng=-180;lng<180;lng+=1.08/cos(lat*rad)){
        if(data[4*(Math.floor((90-lat)*4)*mask.width+Math.floor((lng+180)*4))]>120)
          land.push([lat,lng]);
      }
    }
    paint();
  };
  image.src='/assets/land.png';
  function project(lat,lng){
    const a=lat*rad,b=(lng-lon)*rad,h=cos(a)*cos(b);
    return [512+440*cos(a)*sin(b),512-440*(sin(a)*cos(tilt)-h*sin(tilt)),sin(a)*sin(tilt)+h*cos(tilt)];
  }
  function paint(){
    ctx.clearRect(0,0,1024,1024);
    const ocean=ctx.createRadialGradient(400,330,30,512,512,458);
    for(const [t,c] of [[0,'#183f52'],[.7,'#0a2139'],[.91,'#091a2e'],[1,'#326887']]) ocean.addColorStop(t,c);
    ctx.beginPath();ctx.arc(512,512,440,0,Math.PI*2);
    ctx.fillStyle=ocean;ctx.shadowColor='#46babb66';ctx.shadowBlur=54;ctx.fill();ctx.shadowBlur=0;
    ctx.lineWidth=2;ctx.strokeStyle='#7ed9e090';ctx.stroke();
    ctx.strokeStyle='#91d2dc36';ctx.lineWidth=1.15;
    function curve(points){
      ctx.beginPath();let visible=false;
      for(const [x,y,z] of points){
        if(z>=0) visible?ctx.lineTo(x,y):ctx.moveTo(x,y);
        visible=z>=0;
      }
      ctx.stroke();
    }
    for(let a=-75;a<=75;a+=15) curve(Array.from({length:361},(_,i)=>project(a,i)));
    for(let b=0;b<360;b+=15) curve(Array.from({length:181},(_,i)=>project(i-90,b)));
    ctx.fillStyle='#80e5d6';
    for(const [a,b] of land){
      const [x,y,z]=project(a,b);
      if(z<=0)continue;
      ctx.globalAlpha=.32+.63*z;
      ctx.beginPath();ctx.arc(x,y,1.25+1.35*z,0,Math.PI*2);ctx.fill();
    }
    ctx.globalAlpha=1;
    pins.forEach((pin,i)=>{
      const [x,y,z]=project(sites[i][1],sites[i][2]);
      pin.hidden=z<.08;
      pin.style.left=x/10.24+'%';
      pin.style.top=y/1024*canvas.clientHeight+'px';
      pin.style.zIndex=i===active?2:1;
    });
  }
  canvas.onpointerdown=e=>{
    cancelAnimationFrame(animation);
    drag=[e.clientX,lon];canvas.setPointerCapture(e.pointerId);
  };
  canvas.onpointermove=e=>{
    if(drag){lon=drag[1]-(e.clientX-drag[0])*145/canvas.clientWidth;paint()}
  };
  canvas.onlostpointercapture=()=>drag=null;
  new ResizeObserver(paint).observe(canvas);
})();
