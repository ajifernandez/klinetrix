'use client'

import { useEffect } from 'react'
import { useParams } from 'next/navigation'

/** Notes are append-only now: the old edit screen just returns to the patient (use «Corregir» there). */
export default function EditRecordRedirect() {
  const { id } = useParams() as { id: string }
  useEffect(() => { window.location.replace(`/doctor/patients/${id}`) }, [id])
  return null
}
