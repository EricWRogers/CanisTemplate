[OPENGL VERSION]

//#ifdef GL_ES
//    precision mediump float;
//#endif

in vec3 fragmentPosition;
in vec4 fragmentColor;
in vec2 fragmentUV;

//This is the 3 component float vector that gets outputted to
//the screen for each pixel

out vec4 outFragColor;

uniform sampler2D mySampler;
uniform float TIME;
uniform bool sdfText;

void main() {
	vec2 movedUV = fragmentUV;// + vec2(TIME, TIME);
	vec4 sampleColor = texture(mySampler, movedUV);
	vec4 color = sampleColor * fragmentColor;
	if (sdfText) {
		float width = max(fwidth(sampleColor.a) * .5, .5 / 255.0);
		float coverage = smoothstep(128.0 / 255.0 - width, 128.0 / 255.0 + width, sampleColor.a);
		color = vec4(fragmentColor.rgb, fragmentColor.a * coverage);
	}

	if (color.a <= 0.0f)
		discard;

	outFragColor = color;
}
