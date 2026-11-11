[OPENGL VERSION]
in vec2 fragmentUV;
uniform sampler2D inputTexture;
uniform sampler2D sceneDepthTexture;
uniform mat4 inverseProjection;
uniform mat4 inverseView;
uniform int hasSceneDepth;
uniform vec2 texelSize;
uniform vec2 resolution;
uniform float fogClearDistance;
uniform float fogDensity;
uniform float fogHeight;
uniform float fogHeightFalloff;
uniform float fogMaxOpacity;
uniform vec3 fogColor;
uniform float blurStartDistance;
uniform float blurEndDistance;
uniform float distanceBlurRadius;
uniform float distanceBlurStrength;
out vec4 color;

vec3 viewPosition(vec2 uv, float depth)
{
    vec4 position = inverseProjection * vec4(uv * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0);
    return position.xyz / max(position.w, 0.000001);
}

void main()
{
    vec4 source = texture(inputTexture, fragmentUV);
    float depth = texture(sceneDepthTexture, fragmentUV).r;
    // Screen UI and the nearby weapon remain sharp; sky retains its space appearance.
    if (hasSceneDepth == 0 || depth >= 0.9999999)
    {
        color = source;
        return;
    }
    vec3 view = viewPosition(fragmentUV, depth);
    float distance = length(view);
    float blur = smoothstep(blurStartDistance, max(blurStartDistance + 1.0, blurEndDistance), distance);
    vec3 filtered = source.rgb;
    if (blur > 0.001 && distanceBlurRadius > 0.0 && distanceBlurStrength > 0.0)
    {
        const vec2 offsets[8] = vec2[](vec2(-1,-1),vec2(0,-1),vec2(1,-1),vec2(-1,0),vec2(1,0),vec2(-1,1),vec2(0,1),vec2(1,1));
        vec3 sum = source.rgb * 2.0;
        float weight = 2.0;
        vec2 radius = texelSize * distanceBlurRadius * max(resolution.y / 720.0, 0.1) * blur;
        for (int i = 0; i < 8; ++i)
        {
            vec2 uv = fragmentUV + offsets[i] * radius;
            float sampleDepth = texture(sceneDepthTexture, uv).r;
            // Never pull foreground weapons/HUD into a distant surface's blur.
            float sampleDistance = length(viewPosition(uv, sampleDepth));
            if (sampleDepth < 0.9999999 && sampleDistance >= blurStartDistance)
            {
                sum += texture(inputTexture, uv).rgb;
                weight += 1.0;
            }
        }
        filtered = mix(source.rgb, sum / weight, blur * distanceBlurStrength);
    }
    float fog = 0.0;
    if (distance > fogClearDistance && fogDensity > 0.0)
    {
        vec3 eye = (inverseView * vec4(0,0,0,1)).xyz;
        vec3 world = (inverseView * vec4(view,1)).xyz;
        vec3 start = mix(eye, world, min(1.0, fogClearDistance / max(distance, 0.001)));
        float density = 0.0;
        for (int i = 0; i < 4; ++i)
        {
            float height = mix(start.y, world.y, (float(i) + 0.5) / 4.0);
            density += exp(-max(0.0, height - fogHeight) * fogHeightFalloff);
        }
        fog = min(fogMaxOpacity, 1.0 - exp(-fogDensity * (distance - fogClearDistance) * density / 4.0));
    }
    color = vec4(mix(filtered, fogColor, fog), source.a);
}
