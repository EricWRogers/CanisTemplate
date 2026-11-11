[OPENGL VERSION]

layout(location = 0) in vec3 vertexPosition;

uniform mat4 P;
uniform mat4 V;
uniform float depthBias;

void main()
{
    gl_Position = P * V * vec4(vertexPosition, 1.0);
    gl_Position.z -= depthBias * gl_Position.w;
}
