'use client'

import { useEffect } from 'react'

export default function AdminPrescriptionsRedirect() {
  useEffect(() => { window.location.replace('/doctor/prescriptions') }, [])
  return null
}
