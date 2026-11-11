[OPENGL VERSION]

#ifdef GL_ES
    precision highp float;
    precision highp sampler3D;
#endif

out vec4 FragColor;
in vec3 TexCoords;

uniform samplerCube skybox;
uniform bool canisProbeCapture;
uniform samplerCube skyboxTarget;
uniform bool skyboxAvailable,skyboxTargetAvailable;
uniform float skyboxBlend,skyboxIntensity,skyboxTargetIntensity;

uniform bool cloudsEnabled;
uniform sampler3D cloudNoise;
uniform vec3 cloudCameraPosition,cloudBoundsMin,cloudBoundsMax;
uniform vec3 cloudLightDirection,cloudLightColor,cloudAmbientColor;
uniform vec2 cloudWindOffset;
uniform float cloudNoiseScale,cloudCoverage,cloudDensity,cloudExtinction;
uniform int cloudSteps;

// A box of actual 3D density: camera translation produces parallax, and a
// view from inside the layer traverses the same volume as a view from below.
float cloudShape(vec3 world)
{
    vec3 span=cloudBoundsMax-cloudBoundsMin;
    vec3 p=(world-cloudBoundsMin)/span;
    float vertical=smoothstep(0.,.09,p.y)*(1.-smoothstep(.72,1.,p.y));
    vec2 edge=min(p.xz,vec2(1)-p.xz);
    float horizontal=smoothstep(0.,.09,min(edge.x,edge.y));
    if(vertical*horizontal<=0.) return 0.;
    vec3 uv=(world-vec3(cloudWindOffset.x,0.,cloudWindOffset.y))*cloudNoiseScale;
    vec2 noise=texture(cloudNoise,uv).rg;
    float billows=texture(cloudNoise,uv*2.+vec3(.137,.371,.719)).r;
    float shape=mix(noise.r,billows,.28)-.08*smoothstep(.12,.94,p.y);
    // Keep density contrast at high coverage instead of saturating the entire
    // layer into a uniformly opaque slab. The height taper rounds the tops.
    float threshold=.66-.30*cloudCoverage;
    float body=smoothstep(threshold-.035,threshold+.09,shape);
    float erosion=(1.-noise.g)*.13*(1.-body);
    return max(body-erosion,0.)*vertical*horizontal*cloudDensity;
}

vec3 cloudRadiance(vec3 background,vec3 ray)
{
    // Safe slab intersection includes horizontal rays and a camera in the box.
    vec3 safeRay=mix(vec3(-1.),vec3(1.),step(vec3(0),ray))*max(abs(ray),vec3(.00001));
    vec3 first=(cloudBoundsMin-cloudCameraPosition)/safeRay;
    vec3 last=(cloudBoundsMax-cloudCameraPosition)/safeRay;
    vec3 nearAxis=min(first,last),farAxis=max(first,last);
    float enter=max(0.,max(nearAxis.x,max(nearAxis.y,nearAxis.z)));
    float leave=min(4000.,min(farAxis.x,min(farAxis.y,farAxis.z)));
    if(leave<=enter) return background;
    float thickness=cloudBoundsMax.y-cloudBoundsMin.y;
    // Oblique views traverse a longer path. Spend samples there rather than
    // allowing a fixed 24 slices to become visible horizontal bands.
    int count=clamp(int(ceil(float(cloudSteps)*sqrt(max((leave-enter)/thickness,1.)))),8,64);
    float stride=(leave-enter)/float(count);
    float transmission=1.;
    vec3 scattering=vec3(0);
    float phase=.45+1.8*pow(max(dot(ray,cloudLightDirection),0.),12.);
    // Fixed per-pixel stratification: no frame-varying noise or pause shimmer.
    float jitter=.18+.64*fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
    for(int stepIndex=0;stepIndex<64;++stepIndex)
    {
        if(stepIndex>=count || transmission<.012) break;
        vec3 point=cloudCameraPosition+ray*(enter+(float(stepIndex)+jitter)*stride);
        float density=cloudShape(point);
        if(density<.001) continue;
        // Three cone samples provide volume self-shadowing, independently of
        // the surface shadow map. Captures always use the same wind time zero.
        float shadowDepth=0.;
        float lightStride=thickness*.23;
        for(int lightStep=1;lightStep<=3;++lightStep)
            shadowDepth+=cloudShape(point+cloudLightDirection*(float(lightStep)*lightStride))*lightStride;
        float sunlight=exp(-shadowDepth*cloudExtinction);
        float height=clamp((point.y-cloudBoundsMin.y)/thickness,0.,1.);
        float ambientOcclusion=.35+.65*exp(-density*thickness*cloudExtinction*.5);
        vec3 incident=cloudAmbientColor*(.35+.8*height)*ambientOcclusion+cloudLightColor*sunlight*(.24+.64*phase);
        float opacity=1.-exp(-density*cloudExtinction*stride);
        scattering+=transmission*opacity*incident;
        transmission*=1.-opacity;
    }
    return background*transmission+scattering;
}

void main()
{
    vec3 a=skyboxAvailable ? pow(max(texture(skybox, TexCoords).rgb,vec3(0)),vec3(2.2))*skyboxIntensity : vec3(0);
    vec3 b=skyboxTargetAvailable ? pow(max(texture(skyboxTarget, TexCoords).rgb,vec3(0)),vec3(2.2))*skyboxTargetIntensity : vec3(0);
    vec3 radiance=mix(a,b,clamp(skyboxBlend,0.,1.));
    if(cloudsEnabled) radiance=cloudRadiance(radiance,normalize(TexCoords));
    FragColor=vec4(canisProbeCapture ? radiance : pow(max(radiance,vec3(0)),vec3(1./2.2)),1);
}
