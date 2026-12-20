from device_identity.device import DeviceIdentity


def activate(service):
    device = DeviceIdentity.generate()
    challenge = service.access.challenge(device.public_identity, device.wireguard_public_key, 'activate', service.access.invite())
    service.access.complete(device.prove_transport_key(challenge['challenge']), 'activate')
    return device
