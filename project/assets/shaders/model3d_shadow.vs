[OPENGL VERSION]
[CANIS SKINNING]

layout (location = 0) in vec3 vertexPosition;
layout (location = 1) in vec3 vertexNormal;
layout (location = 2) in vec2 vertexUV;
layout (location = 3) in mat4 instanceM;

uniform mat4 M;
uniform bool useInstanceMatrix;
uniform mat4 lightSpaceMatrix;

void main()
{
    mat4 modelMatrix = useInstanceMatrix ? instanceM : M;
    vec3 position = vertexPosition;
    vec3 normal = vertexNormal;
    CanisSkin(position, normal);
    gl_Position = lightSpaceMatrix * modelMatrix * vec4(position, 1.0);
}
