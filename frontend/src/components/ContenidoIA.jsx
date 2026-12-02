import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { CheckCircle2, RotateCcw, Sparkles, X } from 'lucide-react'

import { api, parseApiError } from '../api/client'
import { Alert, Button, CheckboxField, Chip, Field, TextAreaField } from './ui'

const MIN_TEXTO = 10
const MAX_DESCRIPCION = 2000 // igual que el servidor

/** Une la descripción actual con el contenido generado (y, si se pide, las respuestas). */
function unirDescripcion(descripcion, contenido, solucionario, conRespuestas) {
    return [descripcion.trim(), contenido.trim(), conRespuestas ? solucionario.trim() : '']
        .filter(Boolean)
        .join('\n\n')
}

/**
 * Paso opcional de «Nueva actividad»: la IA redacta los ejercicios, preguntas o la lectura
 * que pide la descripción («resolver 5 sumas de fracciones» -> los 5 ejercicios). En
 * Matemática el servidor comprueba las cuentas. Nada se publica hasta que el docente lo agrega.
 */
export default function ContenidoIA({ paralelo, asignatura, descripcion, tema, onAgregar }) {
    const [cantidad, setCantidad] = useState('')
    const [resultado, setResultado] = useState(null)
    const [contenido, setContenido] = useState('')
    const [conRespuestas, setConRespuestas] = useState(false)

    const generar = useMutation({
        mutationFn: async () =>
            (
                await api.post('/activities/actividades/generar-contenido/', {
                    paralelo,
                    asignatura: Number(asignatura),
                    texto: descripcion.trim(),
                    tema: tema.trim(),
                    cantidad: cantidad ? Number(cantidad) : null,
                })
            ).data,
        onSuccess: (data) => {
            setResultado(data)
            setContenido(data.contenido)
            setConRespuestas(false)
        },
    })

    const error = generar.isError ? parseApiError(generar.error) : null
    const faltaTexto = descripcion.trim().length < MIN_TEXTO
    const unido = resultado ? unirDescripcion(descripcion, contenido, resultado.solucionario, conRespuestas) : ''
    const muyLargo = unido.length > MAX_DESCRIPCION

    function descartar() {
        setResultado(null)
        setContenido('')
        generar.reset()
    }

    function agregar() {
        onAgregar(unido)
        descartar()
    }

    return (
        <div className="space-y-4 rounded-2xl border border-brand-200 bg-brand-50/50 p-4">
            <div>
                <p className="flex items-center gap-2 font-bold text-navy-900">
                    <Sparkles className="size-4 text-brand-700" aria-hidden="true" />
                    Contenido con IA <span className="text-sm font-semibold text-ink-500">(opcional)</span>
                </p>
                <p className="mt-1 text-sm text-ink-500">
                    La IA redacta los ejercicios, preguntas o la lectura que pide la descripción. Revísalo antes de publicar.
                </p>
            </div>

            {!resultado && (
                <div className="flex flex-wrap items-end gap-3">
                    <Field
                        label="Cantidad"
                        type="number"
                        min={1}
                        max={15}
                        inputMode="numeric"
                        placeholder="Auto"
                        value={cantidad}
                        onChange={(e) => setCantidad(e.target.value.replace(/\D/g, '').slice(0, 2))}
                        className="w-28"
                    />
                    <Button
                        variant="secondary"
                        onClick={() => generar.mutate()}
                        loading={generar.isPending}
                        disabled={!asignatura || faltaTexto || (cantidad && (Number(cantidad) < 1 || Number(cantidad) > 15))}
                    >
                        <Sparkles className="size-4" aria-hidden="true" />
                        Generar contenido con IA
                    </Button>
                </div>
            )}
            {!resultado && (!asignatura || faltaTexto) && (
                <p className="text-sm text-ink-500">
                    {!asignatura ? 'Elige la asignatura para generar el contenido.' : `Escribe en la descripción qué deben hacer (al menos ${MIN_TEXTO} caracteres).`}
                </p>
            )}
            {generar.isPending && <p className="text-sm font-semibold text-ink-500">Generando… puede tardar hasta un minuto.</p>}
            {error && <Alert>{error.fields.texto ?? error.fields.asignatura ?? error.fields.cantidad ?? error.message}</Alert>}

            {resultado && (
                <>
                    {resultado.advertencias?.length > 0 && (
                        <Alert tone="warn">
                            <ul className="list-disc space-y-0.5 pl-4">
                                {resultado.advertencias.map((a) => (
                                    <li key={a}>{a}</li>
                                ))}
                            </ul>
                        </Alert>
                    )}
                    {resultado.verificados > 0 && (
                        <p className="flex items-center gap-1.5 text-sm font-semibold text-ok-600">
                            <CheckCircle2 className="size-4" aria-hidden="true" />
                            {resultado.verificados === resultado.items.length
                                ? 'Se comprobaron todas las respuestas.'
                                : `Se comprobaron ${resultado.verificados} de ${resultado.items.length} respuestas.`}
                        </p>
                    )}
                    <TextAreaField
                        label="Contenido generado"
                        rows={Math.min(14, Math.max(6, contenido.split('\n').length + 1))}
                        value={contenido}
                        onChange={(e) => setContenido(e.target.value)}
                        hint="Puedes editarlo antes de agregarlo."
                    />
                    {resultado.solucionario && (
                        <details className="rounded-xl border border-line bg-white px-4 py-3 text-sm">
                            <summary className="cursor-pointer font-bold text-navy-900">
                                Respuestas <Chip tone="brand">para el docente</Chip>
                            </summary>
                            <pre className="mt-2 font-sans whitespace-pre-wrap text-ink-700">{resultado.solucionario.replace(/^Respuestas:\n/, '')}</pre>
                        </details>
                    )}
                    <CheckboxField
                        label="Incluir las respuestas en la actividad"
                        hint="Si lo marcas, el representante también verá las respuestas."
                        checked={conRespuestas}
                        onChange={(e) => setConRespuestas(e.target.checked)}
                    />
                    {muyLargo && (
                        <Alert tone="warn">
                            La descripción quedaría con {unido.length} caracteres (máximo {MAX_DESCRIPCION}). Acorta el contenido o la descripción.
                        </Alert>
                    )}
                    <div className="flex flex-wrap justify-end gap-2">
                        <Button variant="ghost" onClick={descartar}>
                            <X className="size-4" aria-hidden="true" />
                            Descartar
                        </Button>
                        <Button variant="secondary" onClick={() => generar.mutate()} loading={generar.isPending}>
                            <RotateCcw className="size-4" aria-hidden="true" />
                            Generar otra vez
                        </Button>
                        <Button onClick={agregar} disabled={muyLargo || !contenido.trim()}>
                            Agregar a la descripción
                        </Button>
                    </div>
                </>
            )}
        </div>
    )
}
