JENKINS_AGENTS=1
JENKINS_AGENT_DISK_SIZE=20480 # in MB
K8S_SLAVES=1
ANSIBLE_SSH_PUBLIC_KEY = File.read("./ansible-credentials/ansible.pub").strip

Vagrant.configure("2") do |config|
  config.vm.box = "bento/debian-13"

  # Install the vagrant-hostmanager plugin :
  # vagrant plugin install vagrant-hostmanager
  config.hostmanager.enabled = true
  config.hostmanager.manage_host = true
  config.hostmanager.manage_guest = true
  config.hostmanager.ignore_private_ip = false
  config.hostmanager.include_offline = true

  # Global provisioning
  config.vm.provision "shell",
    env: {
      ANSIBLE_SSH_PUBLIC_KEY: ANSIBLE_SSH_PUBLIC_KEY,
    },
    inline: <<-SHELL
      sudo apt-get update -y
      sudo apt-get upgrade -y

      sudo id -u ansible &>/dev/null || sudo useradd -m ansible
      sudo usermod -aG sudo ansible

      mkdir -p /home/ansible/.ssh
      chmod 700 /home/ansible/.ssh
      echo "${ANSIBLE_SSH_PUBLIC_KEY}" > /home/ansible/.ssh/authorized_keys
      chmod 600 /home/ansible/.ssh/authorized_keys
      chown -R ansible:ansible /home/ansible/.ssh

      echo "ansible ALL=(ALL) NOPASSWD:ALL" | sudo tee /etc/sudoers.d/ansible
      sudo chmod 440 /etc/sudoers.d/ansible

      sudo tee /etc/ssh/sshd_config.d/99-ansible.conf > /dev/null <<EOF
PasswordAuthentication yes
PubkeyAuthentication yes
AuthorizedKeysFile .ssh/authorized_keys
EOF
      sudo systemctl restart ssh
    SHELL

  ip_frag = 4

  # Setup the K8s control plane
  config.vm.define "k8s-master.cluster.local" do |node|
    node.vm.hostname = "k8s-master.cluster.local"
    node.vm.network "private_network", ip: "192.168.56.#{ip_frag}"

    node.vm.provider "virtualbox" do |vb|
      vb.memory = 2048
      vb.cpus = 2
    end
    ip_frag = ip_frag + 1
  end


  # Setup the K8s worker node plane
  (1..K8S_SLAVES).each do |i|
    config.vm.define "k8s-slave-#{i}.cluster.local" do |node|
      node.vm.hostname = "k8s-slave-#{i}.cluster.local"
      node.vm.network "private_network", ip: "192.168.56.#{ip_frag}"
      node.hostmanager.aliases = ["jenkins.cluster.local", "registry.cluster.local", "gitlab.cluster.local"]

      node.vm.provider "virtualbox" do |vb|
        vb.memory = 2048
        vb.cpus = 2
      end
      ip_frag = ip_frag + 1
    end
  end

  # Setup the Jenkins Agent
  (1..JENKINS_AGENTS).each do |i|
    config.vm.define "jenkins-agent-#{i}.cluster.local" do |node|
      node.vm.hostname = "jenkins-agent-#{i}.cluster.local"
      node.vm.network "private_network", ip: "192.168.56.#{ip_frag}"

      node.vm.provider "virtualbox" do |vb|
        vb.memory = 2048
        vb.cpus = 2
      end

      node.vm.provision "shell", inline: <<-SHELL
        sudo mount -o remount,size=5G /tmp/
        sudo mount -o remount,size=5G /dev/shm/
      SHELL

      ip_frag = ip_frag + 1
    end
  end
end
