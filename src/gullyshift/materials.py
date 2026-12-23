"""Linear-light material and light-space transforms for the GL 3.3 path."""

import random
from functools import lru_cache


@lru_cache(maxsize=1)
def asphalt():
    """Periodic aggregate. RG tangent normal XY, B roughness, A micro-occlusion."""
    noise = random.Random(3852).randbytes(256**2)
    pixels = bytearray()
    for i, v in enumerate(noise):
        x = i % 256
        dx = noise[i - x + (x + 1) % 256] - noise[i - x + (x - 1) % 256]
        dy = noise[(i + 256) % 65536] - noise[i - 256]
        pixels.extend((128 + dx // 5, 128 + dy // 5, 135 + v // 3, 118 + v // 2))
    return bytes(pixels)


VERTEX = """
#version 330
in vec3 p,n,color;
in vec2 uv;
in float kind;
in vec4 instance;
uniform vec3 eye, origin, player;
uniform vec2 heading, lens;
uniform float yaw, roll, pitch, spin, dive, sprayPhase;
uniform int passID;
uniform vec4 damage;
out vec3 local,world,normal,tint,lightSpace;
out vec2 tex;
flat out float material;
vec3 rotate(vec3 v) {
    float c=cos(spin+dive), s=sin(spin+dive);
    v.xz=mat2(c,-s,s,c)*v.xz;
    c=cos(roll); s=sin(roll);
    v.yz=mat2(c,s,-s,c)*v.yz;
    c=cos(yaw); s=sin(yaw);
    v.xy=mat2(c,s,-s,c)*v.xy;
    return v;
}
void main(){
    local=p;
    vec3 q=p;
    if(kind==10. || kind==14. || kind==15.) q=vec3(instance.xy,0.)+vec3(
        mat2(cos(instance.w),sin(instance.w),-sin(instance.w),cos(instance.w))*p.xy,p.z)
        *instance.z;
    if(kind==17.){
        float age=fract(p.x*.618+sprayPhase);
        float side=1.-2.*mod(p.x,2.);
        float radius=1.2+age*2.4;
        q=vec3(-15.-age*21.,side*(7.+age*9.+sin(p.x*43.)*2.3)+uv.x*radius,
               1.+age*(3.+2.*sin(p.x*17.))+uv.y*radius);
    }
    vec3 surfaceNormal=n;
    if(kind==14. || kind==15.)
        surfaceNormal.xy=mat2(cos(instance.w),sin(instance.w),-sin(instance.w),cos(instance.w))*n.xy;
    float endHit=max(damage.x*smoothstep(5.,17.,p.x),damage.y*smoothstep(5.,17.,-p.x));
    float sideHit=max(damage.z*smoothstep(3.,8.,-p.y),damage.w*smoothstep(3.,8.,p.y));
    q.x*=1.-endHit*.21;
    q.y*=1.-sideHit*.22;
    q.z+=endHit*(.8+sin(p.y*1.55)*.88+sin(p.x*2.7)*.58)+sideHit*sin(p.x)*.52;
    world=origin+rotate(q);
    normal=normalize(rotate(surfaceNormal)); tint=color; tex=uv; material=kind;
    vec3 rel=world-player;
    lightSpace=vec3((rel.xy+vec2(.611111,.875)*rel.z)/340.,-rel.z/320.);
    if(passID==1){gl_Position=vec4(lightSpace,1.);return;}
    if(passID==2 && (kind==1. || kind==9.)){gl_Position=vec4(2.,0.,0.,1.);return;}
    vec3 r=world-eye;
    if(passID==2) r.z=.64-world.z-eye.z;
    float z=dot(r.xy,heading);
    float depth=z*cos(pitch)-r.z*sin(pitch);
    float up=z*sin(pitch)+r.z*cos(pitch);
    float x=dot(r.xy,vec2(-heading.y,heading.x));
    gl_Position=vec4(x*lens.x,up*lens.y,1.0013*depth-4.003,depth);
}
"""

FRAGMENT = """
#version 330
uniform vec3 eye, sky, sun, player;
uniform vec3 paintColor, bodySize;
uniform int decal;
uniform vec2 beam;
uniform float night, wet, brake, mirrorScale;
uniform int passID, quality, shadows, mirrors, indoors;
uniform vec4 view, damage;
uniform sampler2D grain, atlas, reflection;
uniform sampler2DShadow depths;
uniform vec2 poles[6];
in vec3 local, world,normal,tint,lightSpace;
in vec2 tex;
flat in float material;
out vec4 frag;
float sat(float x){return clamp(x,0.,1.);}
vec3 linearize(vec3 x){
 return mix(x/12.92,pow((x+.055)/1.055,vec3(2.4)),step(.04045,x));
}
vec3 display(vec3 x){
 x=max(vec3(0.),x);
 x=clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);
 return mix(x*12.92,1.055*pow(x,vec3(1./2.4))-.055,step(.0031308,x));
}
float shadow(){
 vec3 q=lightSpace*.5+.5;
 float edge=max(abs(lightSpace.x),abs(lightSpace.y));
 if(shadows==0||edge>=1.)return 1.;
 q.z-=.00185;
 float v=texture(depths,q);
 if(quality==1){
    vec2 d=vec2(.00077,.00077);
    v+=texture(depths,q+vec3(d,0))+texture(depths,q-vec3(d,0))+
       texture(depths,q+vec3(d.x,-d.y,0))+texture(depths,q+vec3(-d.x,d.y,0));
    v*=.2;
 }
 return mix(.21+.79*v,1.,smoothstep(.85,1.,edge));
}
vec3 environment(vec3 r){
 float az=atan(r.y,r.x);
 float mask=.09+.068*sin(az*7.)+.046*cos(az*23.);
 float h=smoothstep(mask-.025,mask+.02,r.z);
 if(indoors==1){
    float bars=1.-smoothstep(.02,.046,abs(abs(r.z)-.64));
    return vec3(.034,.041,.047)+vec3(.58,.68,.8)*smoothstep(.03,.9,r.z)+bars*1.7;
 }
 return mix(vec3(.033,.042,.044),linearize(sky)*1.4+vec3(.065,.081,.12),
     h)*(1.-night*.53)+vec3(.55,.37,.18)*(1.-night)*pow(sat(dot(r,normalize(sun))),10.);
}
void main(){
 int m=int(material+.1);
 vec3 base=tint;
 // Appearance changes use the same welded packed vertices and normals.
 if(length(tint-vec3(241.,105.,40.)/255.)<.001){
    base=paintColor;
    vec3 q=local/bodySize;
    if(m==2 && decal==1 && q.z>.78 && abs(normal.z)>.55 &&
       abs(abs(q.y)-.185)<.035) base=vec3(.73,.75,.76);
    if(m==2 && decal==2 && abs(normal.y)>.5 && abs(q.x)<.23 &&
       abs(q.z-(.36-.42*q.x))<.033) base=vec3(.73,.75,.76);
 }
 if(m==6||m==10){
    vec4 sampleColor=texture(atlas,tex);
    if(sampleColor.a<.4)discard;
    base*=sampleColor.rgb;
 }
 if(passID==1){frag=vec4(1.);return;}
 if(passID==2 && world.z<.56)discard;
 if(m==13||m==17){frag=vec4(base,.17*(1.-smoothstep(.1,1.,dot(tex,tex))));return;}
 if(m==5){frag=vec4(base,1.);return;}
 if(m==10){
    float fog=1.-exp(-max(0.,distance(eye,world)-90.)*mix(.00128,.00249,wet));
    vec3 leaf=base*mix(vec3(.56,.66,.74)+vec3(.47,.34,.14)*shadow(),vec3(.26,.32,.41),night);
    frag=vec4(mix(leaf,sky,fog),1.);
    return;
 }
 vec3 N=normalize(normal);
 vec3 V=normalize(eye-world);
 if(dot(N,V)<0.) N=-N;
 float dist=distance(eye,world);
 vec3 L=normalize(sun);
 float rough=.72,metal=0.,ao=1.,alpha=1.,puddle=0.;
 vec2 ripple=vec2(0.);
 bool road=m==1||m==9;
 bool coated=m==2||m==3||m==7||m==8;
 if(road){
    vec4 map=texture(grain,tex);
    float macro=texture(grain,tex*.063).a;
    float puddleNoise=texture(grain,tex*.011).a;
    puddle=m==9?1.:wet*smoothstep(.54,.85,.42*macro+.58*puddleNoise);
    // Paired wheel paths and patch repairs follow the road's continuous UVs.
    float laneDist=abs(fract(tex.y*1.32+.5)-.5);
    float rut=1.-smoothstep(.035,.145,abs(laneDist-.23));
    float repair=smoothstep(.815,.86,texture(grain,tex*vec2(.007,.012)).a+.028*map.a);
    base*=1.-.115*rut-.17*repair;
    rough=mix(map.b-.067*rut+.04*repair,.12,puddle);
    ao=map.a;
    ripple=(map.rg*2.-1.)*(.12-.08*puddle);
    vec3 tangent=normalize(dFdx(world)*dFdy(tex.y)-dFdy(world)*dFdx(tex.y));
    N=normalize(N+tangent*ripple.x+cross(N,tangent)*ripple.y);
    base*=mix(.60,1.26,map.a)*(.78+.27*macro)*(.87+.16*puddleNoise)*(1.-.31*wet);
 }else if(coated){
    rough=m==2?.235:.16;
    metal=m==8?.84:(m==2?.32:.04);
    if(m==7)alpha=.73;
 }else if(m==11){
    vec2 brick=tex*vec2(.42,1.3);
    brick.x+=.5*mod(floor(brick.y),2.);
    vec2 a=abs(fract(brick)-.5);
    float mortar=smoothstep(.40,.49,max(a.x,a.y));
    base=mix(base,vec3(.63,.54,.42),mortar*.58);
    base*=.72+.35*texture(grain,floor(brick)/256.).a;
 }else if(m==0){
    base*=.73+.35*texture(grain,world.xy/42.+world.z/29.).a;
 }
 vec3 albedo=linearize(base);
 vec3 H=normalize(L+V);
 float nv=max(.01,dot(N,V)),nl=sat(dot(N,L)),nh=sat(dot(N,H));
 float a2=pow(rough,4.);
 float denom=nh*nh*(a2-1.)+1.;
 float D=a2/(3.14159*denom*denom+.00001);
 float k=(1.+rough)*(1.+rough)*.125;
 float G=1./(4.*(nv*(1.-k)+k)*(nl*(1.-k)+k));
 vec3 F0=mix(vec3(.04),albedo,metal);
 vec3 F=F0+(1.-F0)*pow(1.-sat(dot(V,H)),5.);
 float vis=shadow();

 float day=(1.-night)*(1.-wet*.62);
 vec3 direct=vec3(1.39,1.12,.84)*day;
 vec3 ambient=mix(vec3(.23,.29,.37),vec3(.128,.174,.265),night);
 if(indoors==1)ambient=vec3(.48,.5,.55);
 vec3 col=albedo*ambient*ao*(.68+.32*N.z);
 col+=direct*vis*nl*(albedo*(1.-metal)+D*G*F*.51);
 vec2 q=world.xy-player.xy;
 float d=dot(q,beam),s=abs(dot(q,vec2(-beam.y,beam.x)));
 if(night>.5){
    float light=(1.-smoothstep(6.,19.+max(d,0.)*.25,s))*smoothstep(12.,32.,d)
               *(1.-smoothstep(35.,225.,d))*(1.-smoothstep(10.,36.,world.z));
    col+=light*(albedo+.055)*vec3(2.1,2.,1.72);
    for(int i=0;i<6;i++){
        vec2 delta=world.xy-poles[i];
        float l=1.-smoothstep(0.,100.,length(delta));
        col+=(albedo+.018)*vec3(1.65,1.09,.61)*l*l;
        if(road)col+=pow(sat(dot(reflect(-V,N),normalize(vec3(-delta,50.)))),64.)
           *vec3(1.2,.8,.41)*(.05+puddle);
    }
 }
 if(coated||puddle>.001){
    vec3 r=reflect(-V,N),env=environment(r);
    float rim=pow(1.-sat(nv),4.);
    if(road){
        if(mirrors==1){
            vec2 uv=(gl_FragCoord.xy-view.xy)/view.zw;
            env=mix(env,linearize(texture(reflection,clamp(uv+ripple*.23,.004,.996)*mirrorScale).rgb),.91);
        }
        col=mix(col,env,puddle*(.33+.58*rim));
        col+=vec3(.32,.004,.002)*wet*(1.-smoothstep(0.,6.,abs(s-6.)))
          *smoothstep(-95.,-21.,d)*(1.-smoothstep(-20.,0.,d));
    }else{
        float weight=(m==2?.084:m==8?.51:m==7?.047:.38)+rim*.53;
        col=mix(col,env,min(.93,weight));
        if(m==2){
            float stripLight=pow(sat(1.-abs(r.z-.25)),24.);
            col+=vec3(.54,.62,.77)*stripLight*(.085+.23*vis)*(1.-.64*night);
            col+=vec3(.21,.23,.25)*pow(sat(dot(r,L)),72.)*day*vis;
        }
    }
 }
 if(world.z<.7 && (road || indoors==1)){
    float footprint=length(vec2(max(0.,abs(d)-12.)/16.,s/13.));
    col*=mix(.065,1.,smoothstep(.47,1.15,footprint));
 }

 if(m==4)col=albedo*(.94+night*2.8+(brake>.5&&local.x< -8.?3.:0.));
 if(m==7)col*=.64;
 if(m==15)col=albedo*(.38+night*3.4);
 if(m==16)col=albedo*(brake<0.?3.:.24);
 if(m==6)col+=albedo*.33;
 if(m==12)col=albedo*(.5+night*1.45);
 float hit=max(max(damage.x*smoothstep(2.,20.,local.x),damage.y*smoothstep(2.,20.,-local.x)),
               max(damage.z*smoothstep(3.,9.,-local.y),damage.w*smoothstep(3.,9.,local.y)));
 if(hit>.001 && (m==4 || m==16))col*=1.-smoothstep(.2,.62,hit);
 if(hit>.001 && m==2) {
    float abrasion=texture(grain,vec2(local.x*.014,local.z*.34)).a;
    float streak=smoothstep(.68,.88,abrasion)*smoothstep(.04,.35,hit);
    col=mix(col,vec3(.41,.36,.32),streak);
 }
 if(hit>.001)col=mix(col,vec3(.012),sat(hit*1.65*texture(grain,local.xy/40.+local.z/18.).a));
 float fog=(1.-exp(-max(0.,dist-90.)*mix(.00128,.00249,wet)));
 frag=vec4(mix(display(col),sky,fog),alpha);
}
"""

RESOLVE = """
#version 330
uniform sampler2D image;
uniform int quality;
in vec2 uv;
out vec4 color;
void main(){
 vec3 c=texture(image,uv).rgb;
 if(quality==1){
    vec2 dx=vec2(1.,0.)/vec2(textureSize(image,0)),dy=dx.yx;
    vec3 mean=.25*(texture(image,uv+dx).rgb+texture(image,uv-dx).rgb+
                   texture(image,uv+dy).rgb+texture(image,uv-dy).rgb);
    float edge=smoothstep(.06,.42,length(mean-c));
    c=mix(c,mean,edge*.45);
    for(int i=0;i<8;i++){
        float a=.7854*float(i);
        vec3 p=texture(image,uv+vec2(cos(a),sin(a))*(dx+dy)*4.).rgb;
        c+=max(vec3(0.),p-.78)*.056;
    }
 }
 color=vec4(c,1.);
}
"""
