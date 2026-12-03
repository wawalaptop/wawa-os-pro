#!/bin/bash -e

if [ ! -d "${ROOTFS_DIR}" ]; then
	copy_previous
fi

# En GitHub el disco es limitado: tras copiar la etapa anterior, se borran las copias
# intermedias (stage0-4). Para construcciones locales con CONTINUE=1, poner
# WAWA_LIBERAR_ESPACIO=0 en config.
if [ "${WAWA_LIBERAR_ESPACIO:-1}" = "1" ]; then
	for s in stage0 stage1 stage2 stage3 stage4; do
		if [ -d "${WORK_DIR}/${s}/rootfs" ]; then
			log "Liberando espacio: ${WORK_DIR}/${s}/rootfs"
			rm -rf "${WORK_DIR:?}/${s}/rootfs"
		fi
	done
fi
