// Original parametric fastback preview. X points forward, Y points up.
function showroom(host) {
  const T = THREE, scene = new T.Scene(), camera = new T.PerspectiveCamera(20, 2, .1, 50)
  const renderer = new T.WebGLRenderer({alpha:true, antialias:true})
  renderer.setPixelRatio(Math.min(Math.max(devicePixelRatio,1.75),2))
  host.append(renderer.domElement)
  const material = (color, shininess=45) => new T.MeshPhongMaterial({
    color, shininess, specular:0x545962, side:T.DoubleSide
  })
  const paint=material(0x15171b,65), glass=material(0x0c1017,95)
  const trim=material(0x101115), alloy=material(0x68717b), rubber=material(0x111216,5)
  // Long overhead softboxes and a narrow horizon strip reflected in the clear coat.
  for(const m of [paint,glass]){
    m.specular.setHex(0x090909)
    m.onBeforeCompile=shader=>{
      shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
        vec3 ray = reflect(-normalize(vViewPosition),normal);
        float elevation = ray.y + .075 * ray.x;
        float rim = pow(1.-clamp(dot(normal,normalize(vViewPosition)),0.,1.),3.);
        float ceiling = smoothstep(.28,.64,elevation)*(1.-smoothstep(.65,.73,elevation));
        float bounce = smoothstep(-.53,-.31,elevation)*(1.-smoothstep(-.31,-.26,elevation));
        outgoingLight += vec3(.88,.92,1.) * (.046*ceiling + .017*bounce + .09*rim +
          .105*exp(-abs(elevation-.22)*52.) + .008*max(0.,ray.y));
        #include <opaque_fragment>
      `)
    }
  }
  trim.specular.setHex(0x020202)
  rubber.specular.setHex(0x101010)
  const led = new T.MeshBasicMaterial({color:0xe2fdff})
  const red = new T.MeshBasicMaterial({color:0xff343e})
  function mesh(geometry,mat,x=0,y=0,z=0){
    const m=new T.Mesh(geometry,mat)
    m.position.set(x,y,z)
    scene.add(m)
    return m
  }
  function box(mat,x,y,z,w,h,d){
    return mesh(new T.BoxGeometry(w,h,d),mat,x,y,z)
  }
  // The longitudinal stations are in metres. Each surface uses the same
  // station coordinates so lamps, glass and panel gaps follow the body.
  const axle=1.5025, hub=.369
  const deep=new T.MeshBasicMaterial({color:0x08090b,side:T.DoubleSide})
  const chrome=material(0xb0b4bc,95)
  const disk=material(0x191b20,16)
  disk.specular.setHex(0x020202)
  const brake=material(0x9eae49)
  const lens=material(0x261518)
  function surface(mat,n,m,point){
    const coords=[],faces=[]
    for(let i=0;i<=n;i++)for(let j=0;j<=m;j++){
      coords.push(...point(i/n,j/m))
      if(i&&j){
        const k=i*(m+1)+j
        faces.push(k-m-2,k-m-1,k,k,k-1,k-m-2)
      }
    }
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute(coords,3))
    g.setIndex(faces)
    g.computeVertexNormals()
    return mesh(g,mat)
  }
  function path(mat,fn,r=.008,n=32){
    const points=Array.from({length:n+1},(_,i)=>new T.Vector3(...fn(i/n)))
    mesh(new T.TubeGeometry(new T.CatmullRomCurve3(points),n,r,8,false),mat)
  }
  function line(mat,points,r){
    const curve=new T.CatmullRomCurve3(points.map(p=>new T.Vector3(...p)))
    path(mat,t=>curve.getPoint(t).toArray(),r)
  }
  const mix=(a,b,t)=>a+(b-a)*t
  const bell=(x,w)=>Math.exp(-((x/w)**2))
  // Rounded bumper corners and swept shoulders. Carry the hood highlight
  // over the front haunch, separate from the concave door skin.
  function body(u,v){
    const z=Math.sin(v*Math.PI/2), q=Math.abs(z)
    const x=(u*2-1)*(2.48-.205*q**6-.063*q**22)
    const f=bell(x-axle,.59),b=bell(x+axle,.67)
    const w=.94+.045*b+.043*f-.053*(x/2.52)**8
    const h=.982-.068*x-.115*(x/2.52)**6+.025*f+.013*b
    return [x,h-.046*q*q-.09*q**14+.037*bell(q-.84,.126)*f,(w-.018*q**24)*z]
  }
  surface(paint,120,80,(u,v)=>body(u,2*v-1))
  const sides=(u,t,s)=>{
    const [x,h,w]=body(u,1)
    const arch=bell(Math.abs(x)-axle,.47)
    const y=mix(h,.185,t)
    const inset=.026*bell(t-.52,.24)+.063*t**5-.012*bell(t-.78,.10)
    return [x,y,s*(w-inset*(1-arch)+.008*Math.sin(2*Math.PI*t)+.018*(1-bell(t,.11)))]
  }
  // Cut through both side skins; dark recessed wheel tubs hide the far side.
  const skin=paint.clone()
  skin.color=paint.color
  skin.onBeforeCompile=shader=>{
    paint.onBeforeCompile(shader)
    shader.vertexShader='varying vec3 panel;\n'+shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n panel=position;')
    shader.fragmentShader='varying vec3 panel;\n'+shader.fragmentShader.replace('#include <clipping_planes_fragment>',`
      #include <clipping_planes_fragment>
      if(length(vec2(abs(panel.x)-1.5025,max(panel.y-.369,0.)))<.406) discard;
    `)
  }
  function end(front,v,t){
    const [x,h,z]=body(front,v)
    const q=Math.abs(Math.sin(v*Math.PI/2))
    const dir=front?1:-1
    const side=sides(front,t,1)[2]-body(front,1)[2]
    return [x+dir*(1-q**6)*(.042*Math.sin(t*3.1)-.04*t**3),mix(h,.185,t),z+Math.sign(z)*q**4*side]
  }
  for(const f of [0,1]){
    surface(paint,80,15,(u,t)=>end(f,u*2-1,t))
    path(trim,u=>end(f,u*2-1,.99),.025,70)
  }
  box(deep,0,.186,0,4.55,.026,1.56)
  // Continuous windscreen, curved roof and rear glass.
  function cabin(u,v){
    const x=mix(-2.0,1.21,u)
    const a=Math.sin(Math.PI*u)
    const roof=1.051-.16*u+.515*a**1.36-.085*(bell(u,.07)+bell(1-u,.055))
    const base=1.03-.175*u-.022*a-.097*(bell(u,.08)+bell(1-u,.08))
    const q=Math.abs(v)
    const z=v*(.86-.035*(1-a)-.178*a*(1-q**6))
    const y=mix(roof,base,q**10)-.04*q*q-.011
    return [x,y,z]
  }
  surface(glass,88,54,(u,v)=>cabin(u,v*2-1))
  for(const u of [.275,.705])path(trim,t=>cabin(u,t*2-1),.009)
  for(const s of [-1,1]){
    surface(skin,112,28,(u,t)=>sides(u,t,s))
    // Painted pillars bordering the side glass.
    path(paint,u=>cabin(.04+.924*u,.76*s),.027,60)
    path(trim,u=>cabin(.04+.924*u,.797*s),.011,60)
    path(trim,u=>cabin(.04+.924*u,.986*s),.013,60)
    for(const [u,d] of [[.196,.035],[.513,.029],[.746,.082]]){
      surface(trim,4,20,(a,t)=>{
        const p=cabin(u+d*t+.029*a,s*mix(.79,.99,t))
        p[2]+=.007*s
        return p
      })
    }
    for(const u of [.415,.683]){
      path(deep,t=>sides(u-.012*t*t,t,s),.004)
    }
    for(const u of [.36,.455]){
      path(trim,t=>sides(u+t*.038,.134,s),.016)
      path(paint,t=>sides(u+.002+t*.034,.13,s),.014)
    }
    path(trim,t=>sides(.255+t*.49,.964,s),.037)
    path(alloy,t=>sides(.272+t*.456,.915,s),.008)
    line(trim,[[.695,.941,.81*s],[.686,.964,.956*s],[.72,1,.996*s]],.032)
    mesh(new T.SphereGeometry(1,28,16),trim,.704,1.015,1.015*s).scale.set(.116,.066,.146)
    mesh(new T.SphereGeometry(1,28,16),paint,.71,1.041,1.015*s).scale.set(.114,.052,.144)
    line(led,[[.808,1.014,.99*s],[.8,1.017,1.094*s],[.73,1.017,1.153*s]],.005)
    // Hood seams and paired daytime running lights.
    path(trim,t=>body(.752+.228*t,s*(.36+.08*t)),.004)
    for(const offset of [0,.057]){
      const lamp=t=>body(.902+t*.09,s*(.645-.083*t-offset))
      path(trim,lamp,.022)
      path(led,t=>{const p=lamp(t);p[1]+=.017;return p},.014)
    }
    for(const x of [-axle,axle]){
      function arch(t,r,z){
        const a=t*Math.PI
        return [x+r*Math.cos(a),hub+r*Math.sin(a),s*z]
      }
      surface(deep,64,3,(u,v)=>arch(u,.405,.7+.274*v))
      path(paint,t=>arch(t,.411,.975),.012,64)
      const wheel=(r,d,z,m)=>mesh(new T.CylinderGeometry(r,r,d,64),m,x,hub,z*s).rotation.x=Math.PI/2
      const ring=(r,d,z,m)=>mesh(new T.TorusGeometry(r,d,10,64),m,x,hub,z*s)
      wheel(.359,.212,.839,rubber)
      ring(.332,.037,.931,rubber)
      ring(.293,.018,.949,rubber)
      wheel(.275,.03,.943,deep)
      ring(.265,.008,.964,alloy)
      wheel(.198,.014,.959,disk)
      ring(.18,.003,.968,trim)
      box(brake,x-.137,hub,.973*s,.048,.163,.013)
      wheel(.064,.028,.977,trim)
      wheel(.032,.016,.989,alloy)
      for(let i=0;i<5;i++){
        const a=i*2*Math.PI/5
        for(const sign of [-1,1]){
          const spoke=(t,v)=>{
            const r=.047+t*.216
            const angle=a+.14*t+sign*(.065+.205*t)+(v-.5)*(.032-.014*t)/r
            return [x+r*Math.cos(angle),hub+r*Math.sin(angle),s*(.985+.012*Math.sin(t*Math.PI)-.009*v)]
          }
          surface(alloy,10,2,spoke)
          path(chrome,t=>spoke(t,0),.004,10)
        }
      }
    }
  }
  // Bumper inserts follow the same curvature as the fascia.
  function fascia(f,z,y,depth=.007){
    const v=Math.asin(z/body(f,1)[2])*2/Math.PI
    const h=body(f,v)[1]
    const p=end(f,v,(h-y)/(h-.185))
    p[0]+=(f?1:-1)*depth
    return p
  }
  for(const f of [0,1]){
    const y=f ? .57 : .805
    path(trim,t=>fascia(f,(t-.5)*1.68,y,f ? .007 : -.015),.042,80)
    path(f?led:red,t=>fascia(f,(t-.5)*1.67,y+.013,f ? .048 : .026),f ? .009 : .016,80)
    surface(deep,56,6,(u,v)=>fascia(f,(u-.5)*(1.58-.27*v),.202+.153*v))
    for(let i=0;i<4;i++)path(trim,t=>fascia(f,(t-.5)*(1.5-i*.062),.217+.04*i,.018),.009)
    box(trim,f?2.52:-2.52,f ? .442 : .566,0,.021,.134,.47)
    for(const s of [-1,1]){
      if(f){
        for(let i=0;i<3;i++)path(glass,t=>fascia(f,s*(.55+i*.075+t*.052),.556,.053),.019)
      }else{
        for(let i=0;i<12;i++)path(red,t=>fascia(f,s*(.39+i*.035+.013*t),.784+.027*t,.057),.006)
        path(lens,t=>fascia(f,s*(.57+t*.19),.353,.016),.016)
      }
    }
  }
  // Wrap the tail lamps around the rear corner and recess the lower valance.
  for(const s of [-1,1]){
    const corner=t=>{
      if(t<.58){
        const v=mix(.755,1,t/.58)
        const h=body(0,v)[1]
        const p=end(0,s*v,(h-.815)/(h-.185))
        p[0]-=.026*(1-(t/.58)**3)
        p[2]+=s*.009*(t/.58)
        return p
      }
      const u=.065*(t-.58)/.42
      const h=body(u,1)[1]
      const p=sides(u,(h-.815)/(h-.185),s)
      p[2]+=s*.009
      return p
    }
    path(lens,corner,.026)
    path(red,t=>{const p=corner(t);p[1]+=.016;p[2]+=s*.014;return p},.012)
    for(let j=0;j<3;j++){
      const z=s*(.29+j*.18)
      box(trim,-2.445,.198,z,.135,.085,.018)
    }
  }
  box(alloy,2.507,.67,0,.009,.025,.084)
  path(paint,t=>{const p=body(0,t*1.8-.9);p[0]-=.004;return p},.019,64)
  const badge=document.createElement('canvas')
  badge.width=512
  badge.height=128
  const lettering=badge.getContext('2d')
  lettering.fillStyle='#101114'
  lettering.fillRect(0,0,512,128)
  lettering.fillStyle='#e8edf3'
  lettering.font='bold 54px sans-serif'
  lettering.textAlign='center'
  lettering.fillText('10  EM-P',256,84)
  const plate=new T.MeshBasicMaterial({map:new T.CanvasTexture(badge)})
  for(const dir of [-1,1]){
    mesh(new T.PlaneGeometry(.453,.121),plate,2.535*dir,dir>0?.442:.566,0).rotation.y=dir*Math.PI/2
  }
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=256
  const ctx=canvas.getContext('2d')
  const gradient=ctx.createRadialGradient(128,128,0,128,128,128)
  gradient.addColorStop(0,'#000')
  gradient.addColorStop(.61,'rgba(0,0,0,.88)')
  gradient.addColorStop(1,'rgba(0,0,0,0)')
  ctx.fillStyle=gradient
  ctx.fillRect(0,0,256,256)
  const shadow=new T.MeshBasicMaterial({map:new T.CanvasTexture(canvas),transparent:true,opacity:.58,depthWrite:false})
  mesh(new T.PlaneGeometry(6.8,3.65),shadow).rotation.x=-Math.PI/2
  for(const x of [-axle,axle])for(const z of [-.93,.93]){
    mesh(new T.PlaneGeometry(1.3,.6),shadow,x,0,z).rotation.x=-Math.PI/2
  }

  // Rigid parts share a transform. Batch by material while retaining
  // separate uniforms for the paint, wheel-cut skin and windows.
  const batches=new Map()
  for(const part of scene.children){
    if(part.material.map)continue
    if(!batches.has(part.material))batches.set(part.material,[])
    batches.get(part.material).push(part)
  }
  for(const [mat,parts] of batches){
    if(parts.length<2)continue
    const merged=new T.BufferGeometry()
    const indices=[],positions=[],normals=[]
    for(const part of parts){
      part.updateMatrix()
      const g=part.geometry.applyMatrix4(part.matrix)
      const offset=positions.length/3
      for(const i of g.index.array)indices.push(offset+i)
      for(const n of g.attributes.position.array)positions.push(n)
      for(const n of g.attributes.normal.array)normals.push(n)
      scene.remove(part)
      g.dispose()
    }
    merged.setAttribute('position',new T.Float32BufferAttribute(positions,3))
    merged.setAttribute('normal',new T.Float32BufferAttribute(normals,3))
    merged.setIndex(indices)
    mesh(merged,mat)
  }
  scene.add(new T.HemisphereLight(0xe9f3ff,0x686870,1.03))
  for(const [x,y,z] of [[2,4,3],[-3,2,-3],[-2,1,4]]){
    const light=new T.DirectionalLight(0xffffff,1.12)
    light.position.set(x,y,z)
    scene.add(light)
  }
  const home=.883
  let angle=home,zoom=1,lastWidth=0,lastHeight=0
  function draw(){
    const w=host.clientWidth,h=host.clientHeight
    if(!w||!h)return
    camera.aspect=w/h
    camera.updateProjectionMatrix()
    const r=Math.max(7.75,17.5/camera.aspect)/zoom
    camera.position.set(r*Math.cos(angle),.72+r*.115,r*Math.sin(angle))
    camera.lookAt(0,.76,0)
    if(w!==lastWidth || h!==lastHeight){
      renderer.setSize(w,h,false)
      lastWidth=w
      lastHeight=h
    }
    renderer.render(scene,camera)
  }
  const fingers=new Map()
  const distance=()=>{const [a,b]=fingers.values();return Math.hypot(a.x-b.x,a.y-b.y)}
  host.onpointerdown=e=>{host.setPointerCapture(e.pointerId); fingers.set(e.pointerId,e)}
  host.onlostpointercapture=e=>fingers.delete(e.pointerId)
  host.onpointermove=e=>{
    if(!fingers.has(e.pointerId))return
    const prev=fingers.get(e.pointerId), gap=fingers.size===2?distance():0
    fingers.set(e.pointerId,e)
    if(gap)zoom=Math.min(1.45,Math.max(.8,zoom*distance()/gap))
    else angle+=(e.x-prev.x)*.012
    draw()
  }
  new ResizeObserver(draw).observe(host)
  return {color(hex){paint.color.set(hex);draw()},reset(){angle=home;zoom=1;draw()}}
}
