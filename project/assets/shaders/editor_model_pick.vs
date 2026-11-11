[OPENGL VERSION]

#ifdef GL_ES
    precision mediump float;
#endif
[CANIS SKINNING]

layout (location = 0) in vec3 vertexPosition;

uniform mat4 P;
uniform mat4 V;
uniform mat4 M;

void main()
{
    vec3 position = vertexPosition;
    vec3 normal = vec3(0, 1, 0);
    CanisSkin(position, normal);
    gl_Position = P * V * M * vec4(position, 1.0);
}
