/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.infrastructure.core.persistence;

import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import javax.persistence.EntityManager;
import javax.persistence.EntityManagerFactory;
import javax.persistence.EntityTransaction;
import javax.persistence.FlushModeType;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.transaction.TransactionStatus;
import org.springframework.transaction.support.DefaultTransactionDefinition;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@ExtendWith(MockitoExtension.class)
class ExtendedJpaTransactionManagerTest {

    @Mock
    private EntityManagerFactory entityManagerFactory;

    @Mock
    private EntityManager entityManager;

    @Mock
    private EntityTransaction entityTransaction;

    private ExtendedJpaTransactionManager transactionManager;

    @BeforeEach
    void setUp() {
        given(entityManagerFactory.createEntityManager()).willReturn(entityManager);
        given(entityManager.getTransaction()).willReturn(entityTransaction);

        transactionManager = new ExtendedJpaTransactionManager();
        transactionManager.setEntityManagerFactory(entityManagerFactory);
        transactionManager.afterPropertiesSet();
    }

    @AfterEach
    void tearDown() {
        if (TransactionSynchronizationManager.hasResource(entityManagerFactory)) {
            TransactionSynchronizationManager.unbindResource(entityManagerFactory);
        }
        if (TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.clearSynchronization();
        }
    }

    @Test
    void shouldSetFlushModeCommitAndClearOnReadOnlyResourceLocalTransaction() {
        DefaultTransactionDefinition definition = new DefaultTransactionDefinition();
        definition.setReadOnly(true);

        TransactionStatus status = transactionManager.getTransaction(definition);
        transactionManager.commit(status);

        InOrder order = inOrder(entityTransaction, entityManager);
        order.verify(entityTransaction).begin();
        order.verify(entityManager).setFlushMode(FlushModeType.COMMIT);
        order.verify(entityManager).clear();
        order.verify(entityTransaction).commit();
    }

    @Test
    void shouldNotOverrideFlushModeOrClearOnReadWriteResourceLocalTransaction() {
        DefaultTransactionDefinition definition = new DefaultTransactionDefinition();
        definition.setReadOnly(false);

        TransactionStatus status = transactionManager.getTransaction(definition);
        transactionManager.commit(status);

        verify(entityTransaction).begin();
        verify(entityTransaction).commit();
        verify(entityManager, never()).setFlushMode(FlushModeType.COMMIT);
        verify(entityManager, never()).clear();
    }
}
