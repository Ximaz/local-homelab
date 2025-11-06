#!/bin/bash -x

# TO WORK PROPERLY, THIS SCRIPT REQUIRES A FEW ENVIRONMENT VARIABLES TO BE SET:
# - DOCKER_REGISTRY : The Docker registry from which to pull and push images.
#                     It must be the hostname only, and the port if needed.
# - DOMAIN_NAME : The domain name to which the ingress will expose the whanos
#               : applications.
# The function called 'check_environment_variables' will be executed to make
# sure everything is set.

# This function is used to write an error to the stderr file descriptor and
# exit the main program accordingly.
# It takes one parameters which is the error to write.
function error {
    local reason="${1}"

    >&2 echo "${reason}"
    exit 1
}

# This function checks that all the environment variables requirements are
# satisfied. If not, an error is raised.
function check_environment_variables {
    for ev in "DOCKER_REGISTRY" "DOMAIN_NAME"; do
        [ ! $(env | grep "${ev}=") ] && error "Variable '${ev}' not found."
    done
}

# This function is responsible for detecting the programming language of the
# entrypoint of the project. It will return the name of the programming
# language based on the list it will find in the absolute path of the Jenkins
# agent at : /images/<language>/Dockerfile.<base|standalone>.
# The detection process itself requires the script to be executed at the root
# of the cloned project.
# If no supported language was found for the current project, it will return an
# empty string, which is an error statement.
function detect_language {
    if [ -f Makefile ]; then
        echo "c"
    elif [ -f app/pom.xml ]; then
        echo "java"
    elif [ -f package.json ]; then
        echo "javascript"
    elif [ -f requirements.txt ]; then
        echo "python"
    elif [ -f app/main.bf ]; then
        echo "befunge"
    else
        echo "" # Unsupported programming language
    fi
}

# This funciton is responsible for building the project Docker image.
# It takes one parameter which is the name the the wished image.
# If the programming language of the project is not supported and no Dockerfile
# is provided, an error is raised. If an error occures during the build or the
# push of the image to the registry, an error is also raised.
function build_project_image {
    local project_name="${1}"
    [ ! "${project_name}" ] && error "No project name specified."

    local image_name="${DOCKER_REGISTRY}/whanos-${project_name}"

    if [ -f Dockerfile ]; then
        docker build . -t "${image_name}" \
        || error "An error occured when building the Docker image."
    else
        local language=$(detect_language)
        [ ! "${language}" ] && error "No supported language found."

        local image_path="/images/${language}/Dockerfile.standalone"
        docker build . -f "${image_path}" -t "${image_name}" \
        || error "An error occured when building the Docker image."
    fi

    docker push "${image_name}" \
    || error "An error occured when pushing the Docker image."
    docker tag "${image_name}" "whanos-${project_name}"
}

# This function deploys a kubernetes deployment according to whether it exists
# or not. If it exists, it rolls out the deployent, else, it applies it.
# It takes a single parameter, the name of the project, which is also the name
# given to the deployment.
function kubernetes_deploy_action {
    local name="${1}"

    kubectl get deployment -n whanos -o "name" | grep -q "${name}-deployment" \
    && kubectl rollout restart deployment -n whanos "${name}-deployment" \
    || kubectl apply -f "${name}.deployment.yml"
}

# This function deploys a built Docker image to a new Kubernetes deployment. It
# should only be called upon successful Docker image publishment.
function build_project_container {
    local project_name="${1}"
    local image_name="${DOCKER_REGISTRY}/whanos-${project_name}"

    if [ -f whanos.yml ]; then
        local is_ok=$(python3 /whanos-cli.py "${project_name}" "${image_name}" "${DOMAIN_NAME}" "whanos.yml")

        [ ! "${is_ok}" ] \
        && error "An error occured when translating the whanos.yml file to a Kubernetes deployment."

        kubectl apply -f "${project_name}.ingress.yml"
        kubectl apply -f "${project_name}.service.yml"
        kubernetes_deploy_action "${project_name}"
    fi
}

function main {
    local project_name="${1}"
    local logs="/tmp/${project_name}.log"

    check_environment_variables

    build_project_image "${project_name}" > "${logs}"

    build_project_container "${project_name}" >> "${logs}"

    [ 0 -ne $? ] \
    && error "An error occured when trying to create a new Docker container."

    exit 0
}

main "${@}"
