import { useState, useEffect } from 'react'
import api from '../api/axios'
import toast from 'react-hot-toast'
import { startRegistration } from '@simplewebauthn/browser'

const Passkeys = () => {
  const [passkeys, setPasskeys] = useState([])
  const [loading, setLoading] = useState(true)
  const [deviceName, setDeviceName] = useState('')
  const [registering, setRegistering] = useState(false)

  useEffect(() => {
    fetchPasskeys()
  }, [])

  const fetchPasskeys = async () => {
    try {
      const response = await api.get('/passkeys')
      setPasskeys(response.data.passkeys)
    } catch (error) {
      console.error('Failed to fetch passkeys:', error)
      toast.error('Failed to fetch passkeys')
    } finally {
      setLoading(false)
    }
  }

  const handleRegister = async () => {
    if (!deviceName.trim()) {
      toast.error('Please enter a device name')
      return
    }
    if (!window.PublicKeyCredential) {
      toast.error('Your browser does not support passkeys')
      return
    }

    setRegistering(true)
    try {
      // Get registration options from server
      const { data: options } = await api.post('/passkeys/register/begin')
      console.log('Registration options:', options)

      // Pass directly to @simplewebauthn/browser — it handles all encoding
      const credential = await startRegistration(options)
      console.log('Credential created:', credential)

      // Send credential to server
      const { data } = await api.post('/passkeys/register/complete', {
        credential,
        device_name: deviceName,
      })
      console.log('Registration complete:', data)

      toast.success('Passkey registered successfully!')
      setDeviceName('')
      fetchPasskeys()
    } catch (error) {
      console.error('Passkey registration error:', error)
      if (error.response) {
        toast.error(error.response.data?.error || 'Server error')
      } else if (error.name === 'NotAllowedError') {
        toast.error('Registration cancelled or not allowed by browser')
      } else if (error.name === 'InvalidStateError') {
        toast.error('This passkey is already registered')
      } else if (error.name === 'SecurityError') {
        toast.error('Security error — use HTTPS or localhost')
      } else {
        toast.error(error.message || 'Failed to register passkey')
      }
    } finally {
      setRegistering(false)
    }
  }

  const handleDelete = async (passkeyId) => {
    if (!confirm('Are you sure you want to delete this passkey?')) return

    try {
      await api.delete(`/passkeys/${passkeyId}`)
      toast.success('Passkey deleted successfully')
      fetchPasskeys()
    } catch (error) {
      console.error('Delete passkey error:', error)
      toast.error(error.response?.data?.error || 'Failed to delete passkey')
    }
  }

  if (loading) {
    return (
      <div className="flex justify-center py-12">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500"></div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">Passkeys</h1>

      <div className="card">
        <h2 className="text-xl font-semibold mb-4">Register New Passkey</h2>
        <p className="text-gray-400 mb-4">
          Passkeys allow you to sign in securely using biometrics, security keys, or device authentication.
        </p>
        
        {/* Browser Support Check */}
        {!window.PublicKeyCredential && (
          <div className="bg-red-900 border border-red-700 rounded-lg p-4 mb-4">
            <p className="text-red-200">
              ⚠️ Your browser does not support passkeys. Please use a modern browser like Chrome, Edge, Safari, or Firefox.
            </p>
          </div>
        )}
        
        {/* HTTPS Warning */}
        {window.location.protocol !== 'https:' && window.location.hostname !== 'localhost' && (
          <div className="bg-yellow-900 border border-yellow-700 rounded-lg p-4 mb-4">
            <p className="text-yellow-200">
              ⚠️ Passkeys require HTTPS or localhost. You are currently on {window.location.protocol}//{window.location.hostname}
            </p>
          </div>
        )}
        
        <div className="flex gap-4">
          <input 
            type="text"
            value={deviceName}
            onChange={(e) => setDeviceName(e.target.value)}
            placeholder="Device name (e.g., iPhone, YubiKey, Windows Hello)"
            className="input-field flex-1"
            disabled={registering}
          />
          <button
            onClick={handleRegister}
            disabled={registering || !window.PublicKeyCredential}
            className="btn-primary"
          >
            {registering ? 'Registering...' : 'Register Passkey'}
          </button>
        </div>
        
        {registering && (
          <div className="mt-4 text-sm text-gray-400">
            <p>🔐 Follow your browser's prompts to register your passkey...</p>
          </div>
        )}
      </div>

      <div className="card">
        <h2 className="text-xl font-semibold mb-4">Your Passkeys</h2>
        {passkeys.length === 0 ? (
          <p className="text-gray-400">No passkeys registered yet</p>
        ) : (
          <div className="space-y-3">
            {passkeys.map((passkey) => (
              <div
                key={passkey.id}
                className="flex justify-between items-center p-4 bg-gray-700 rounded-lg hover:bg-gray-650 transition"
              >
                <div>
                  <h3 className="font-semibold">🔑 {passkey.device_name}</h3>
                  <p className="text-sm text-gray-400">
                    Created: {new Date(passkey.created_at).toLocaleDateString()}
                  </p>
                  {passkey.last_used && (
                    <p className="text-sm text-gray-400">
                      Last used: {new Date(passkey.last_used).toLocaleDateString()}
                    </p>
                  )}
                </div>
                <button
                  onClick={() => handleDelete(passkey.id)}
                  className="btn-danger"
                >
                  Delete
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Help Section */}
      <div className="card bg-gray-750">
        <h3 className="text-lg font-semibold mb-2">💡 About Passkeys</h3>
        <div className="text-sm text-gray-400 space-y-2">
          <p>
            Passkeys are a secure, passwordless way to sign in. They use your device's built-in security features like:
          </p>
          <ul className="list-disc list-inside ml-4 space-y-1">
            <li>Face ID or Touch ID (Apple devices)</li>
            <li>Windows Hello (Windows devices)</li>
            <li>Fingerprint or PIN (Android devices)</li>
            <li>Security keys (YubiKey, etc.)</li>
          </ul>
          <p className="mt-3">
            <strong>Requirements:</strong> Your browser must support WebAuthn, and you must be on HTTPS or localhost.
          </p>
        </div>
      </div>
    </div>
  )
}

export default Passkeys
